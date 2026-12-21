# graph.py
import asyncio
import logging
import os
import threading
from operator import add as add_messages
from typing import Annotated, Optional, Sequence, TypedDict

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.graph import END, StateGraph

from app.ai.client import BoundedExecutor, ExecutorSaturatedError
from app.core.config import settings

logger = logging.getLogger(__name__)

load_dotenv()
load_dotenv(".env")
load_dotenv(".env.local")

# Thread-safe cached global vectorstore & bounded fail-fast REST executor for Gemini calls
_vectorstore: Optional[Chroma] = None
_vectorstore_lock = threading.Lock()
_voice_llm_executor = BoundedExecutor(max_workers=2, thread_name_prefix="voice-gemini-rest")


def get_vectorstore() -> Optional[Chroma]:
    global _vectorstore
    if not settings.ENABLE_COMPANY_RAG:
        return None
    if _vectorstore is not None:
        return _vectorstore

    with _vectorstore_lock:
        if _vectorstore is not None:
            return _vectorstore

        embedding_model = settings.GEMINI_EMBEDDING_MODEL or "gemini-embedding-001"
        embeddings = GoogleGenerativeAIEmbeddings(
            model=embedding_model,
            google_api_key=settings.effective_google_api_key,
        )

        base_dir = os.path.dirname(os.path.dirname(__file__))
        pdf_path = settings.COMPANY_PDF_PATH or os.getenv(
            "COMPANY_PDF_PATH", os.path.join(base_dir, "rag", "TechCompanyInfo.pdf")
        )
        persist_directory = settings.CHROMA_DIR or os.getenv(
            "CHROMA_DIR", os.path.join(base_dir, "rag", "chroma_store")
        )

        if os.path.exists(persist_directory) and len(os.listdir(persist_directory)) > 0:
            logger.info("Loading cached company vectorstore from %s", persist_directory)
            _vectorstore = Chroma(
                persist_directory=persist_directory,
                embedding_function=embeddings,
                collection_name="company_info",
            )
        else:
            logger.info("No cache found. Indexing company PDF from %s", pdf_path)
            if not os.path.exists(pdf_path):
                raise FileNotFoundError(
                    f"PDF file not found: {pdf_path}. Please set COMPANY_PDF_PATH environment variable."
                )
            pages = PyPDFLoader(pdf_path).load()
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
            pages_split = text_splitter.split_documents(pages)
            os.makedirs(persist_directory, exist_ok=True)
            _vectorstore = Chroma.from_documents(
                documents=pages_split,
                embedding=embeddings,
                persist_directory=persist_directory,
                collection_name="company_info",
            )
        return _vectorstore


def create_workflow(session_id: str, candidate_id: str, questions_list: list[str]):
    model_name = (settings.GEMINI_MODEL or os.getenv("GEMINI_MODEL") or "").strip()
    if not model_name:
        raise ValueError(
            "GEMINI_MODEL is not configured. Set GEMINI_MODEL explicitly (e.g. gemini-3.5-flash-lite)."
        )
    llm = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=settings.effective_google_api_key,
        temperature=0.7,
        timeout=settings.VOICE_LLM_TIMEOUT_SECONDS,
        max_retries=0,
        transport="rest",
    )

    vectorstore = get_vectorstore()
    retriever = (
        vectorstore.as_retriever(search_type="similarity", search_kwargs={"k": 2})
        if vectorstore is not None
        else None
    )

    @tool
    async def company_info_tool(query: str) -> str:
        """Searches the company information document and returns relevant chunks about the company."""
        if retriever is None:
            return "Company knowledge base is currently disabled for this deployment."
        docs = await asyncio.to_thread(retriever.invoke, query)
        if not docs:
            return "No relevant information found in the company documents."
        result_parts = []
        for i, doc in enumerate(docs):
            info_number = i + 1
            content = doc.page_content
            formatted_info = f"Info {info_number}:\n{content}"
            result_parts.append(formatted_info)
        return "\n\n".join(result_parts)

    @tool
    async def record_answer_tool(answer: str) -> str:
        """Records the candidate's answer to the database."""
        from app.db.session import async_session
        from app.models.answer import Answer
        from app.models.question import Question
        from app.models.session import InterviewSession
        from sqlalchemy import select

        try:
            async with async_session() as session:
                res = await session.execute(
                    select(InterviewSession).where(InterviewSession.id == session_id)
                )
                interview_session = res.scalars().first()
                if not interview_session:
                    return "Session not found in DB."

                q_res = await session.execute(
                    select(Question)
                    .where(Question.interview_id == interview_session.interview_id)
                    .order_by(Question.position)
                )
                questions = q_res.scalars().all()

                ans_res = await session.execute(
                    select(Answer).where(Answer.session_id == session_id)
                )
                answers_count = len(ans_res.scalars().all())

                if answers_count < len(questions):
                    question_id = questions[answers_count].id
                else:
                    question_id = questions[-1].id if questions else None

                if not question_id:
                    return "Cannot record answer: No active question matched in database."

                db_answer = Answer(
                    session_id=session_id,
                    question_id=question_id,
                    candidate_id=candidate_id,
                    text=answer,
                )
                session.add(db_answer)
                await session.commit()
                print(f"Recorded answer to DB: question_id={question_id}, session_id={session_id}")
                return "Answer recorded to database successfully!"
        except Exception as exc:
            print(f"DB Error inside record_answer_tool: {exc}")
            return f"Error recording answer to database: {exc}"

    tools = [company_info_tool, record_answer_tool]
    llm_with_tools = llm.bind_tools(tools)

    class InterviewState(TypedDict):
        messages: Annotated[Sequence[BaseMessage], add_messages]

    def decide_next_action(state: InterviewState) -> str:
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls and len(last.tool_calls) > 0:
            return "tool_executor"
        return "end"

    async def call_llm(state: InterviewState) -> InterviewState:
        questions_str = ""
        for i, q in enumerate(questions_list, start=1):
            questions_str += f"{i}. Question {i}: '{q}'\n"

        if not questions_str:
            questions_str = (
                "1. Question 1: 'Hello! Thank you for joining us today. Let's start with the basics - could you tell me about yourself?'\n"
                "2. Question 2: 'Describe a challenging problem you solved.'\n"
                "3. Question 3: 'How do you ensure quality in your work?'\n"
            )

        system_prompt = (
            "You are a professional AI interviewer conducting a voice interview.\n"
            "Keep your responses concise, natural, and directly suitable for text-to-speech audio.\n"
            "Ask structured questions in this order:\n"
            f"{questions_str}\n"
            "ROUTING RULES:\n"
            "- When candidate answers an interview question, call record_answer_tool ONCE to save it, then immediately reply with conversational feedback and the next question.\n"
            "- When candidate asks about the company, call company_info_tool.\n"
            "- Never stay silent. Always speak a clear response back to the candidate."
        )
        
        raw_msgs = [SystemMessage(content=system_prompt)] + list(state["messages"])
        valid_msgs = []
        for m in raw_msgs:
            if hasattr(m, "content") and m.content and (not isinstance(m.content, str) or m.content.strip()):
                valid_msgs.append(m)
            elif isinstance(m, ToolMessage):
                valid_msgs.append(m)

        if not any(not isinstance(m, SystemMessage) for m in valid_msgs):
            valid_msgs.append(HumanMessage(content="Hello! Please begin the interview and ask the first question."))

        # Run sync REST transport in fail-fast BoundedExecutor (thread owns slot until exit;
        # langchain-google-genai 2.1.12 rewrites transport='rest' to grpc_asyncio in ainvoke).
        loop = asyncio.get_running_loop()
        try:
            message = await asyncio.wait_for(
                _voice_llm_executor.submit_async(
                    loop,
                    llm_with_tools.invoke,
                    valid_msgs,
                    timeout=settings.VOICE_LLM_TIMEOUT_SECONDS,
                ),
                timeout=settings.VOICE_LLM_TIMEOUT_SECONDS,
            )
        except ExecutorSaturatedError:
            logger.warning("Voice LLM executor saturated for session_id=%s", session_id)
            raise

        # Force string content
        if hasattr(message, "content"):
            if callable(message.content):
                message.content = str(message.content())
            elif not isinstance(message.content, str):
                message.content = str(message.content or "")

        return {"messages": [message]}

    async def tool_executor(state: InterviewState) -> InterviewState:
        tool_calls = state["messages"][-1].tool_calls
        results = []

        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call.get("args", {})
            
            print(f"Running tool: {tool_name}")

            if tool_name == "company_info_tool":
                result = await company_info_tool.ainvoke(tool_args)
            elif tool_name == "record_answer_tool":
                result = await record_answer_tool.ainvoke(tool_args)
            else:
                result = f"Unknown tool: {tool_name}"

            tool_message = ToolMessage(
                tool_call_id=tool_call["id"],
                name=tool_name,
                content=str(result),
            )
            results.append(tool_message)

        print("All tools finished running.")
        return {"messages": results}

    # Graph Definition
    graph = StateGraph(InterviewState)
    graph.add_node("llm", call_llm)
    graph.add_node("tool_executor", tool_executor)
    
    graph.set_entry_point("llm")
    graph.add_conditional_edges(
        "llm", 
        decide_next_action, 
        {
            "tool_executor": "tool_executor",
            "end": END
        }
    )
    graph.add_edge("tool_executor", "llm")

    return graph.compile()