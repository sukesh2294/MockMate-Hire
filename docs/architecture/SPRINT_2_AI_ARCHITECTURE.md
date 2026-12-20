# MockMate Hire 2.0 — Sprint 2 AI Intelligence Architecture (Phase 0 Plan)

**Status:** Inspection & Planning Only (no production code modified)  
**Date:** 2026-12-20  
**Scope:** Reusable AI client layer, 7 AI Intelligence modules (A–G), LangGraph adaptive voice engine, fairness/reliability guardrails, provider error handling, and testing strategy.  
**Out of scope for Sprint 2:** Video avatars, microservices, replacing Clerk/LiveKit/Deepgram/Gemini/Cartesia/Chroma, autonomous hiring decisions.

---

## 1. Status Classification Key & Current Codebase Inventory

Every capability below is labeled using actual repository files (never inferred from class existence or README claims):
- **Already implemented** — wired end-to-end and covered by offline tests.
- **Partially implemented** — exists in code with concrete gaps or missing persistence/wiring.
- **Missing** — not present in code.
- **Broken** — contains verified defects that prevent correct execution.
- **Requires live integration verification** — code path exists, but real external API call has not been executed.

### Current Backend AI & Realtime Inventory

| Component | File Path & Lines | Status | Verified Reality |
| --- | --- | --- | --- |
| Provider selection factory | `backend/app/ai/providers.py` (1–170) | **Already implemented** (config/unit); **Requires live verification** | Explicit `STT_PROVIDER=deepgram` (`nova-3`), `LLM_PROVIDER=gemini`, `TTS_PROVIDER=cartesia` (`sonic-3`), explicit fallback `TTS_FALLBACK_PROVIDER=deepgram` (`aura-helios-en`). Verified by 6 offline tests in `backend/tests/test_providers.py`. |
| Reusable structured LLM client | — | **Missing** | `providers.py` only resolves provider metadata and builds LiveKit STT/TTS plugins. No shared LLM runner exists for structured JSON, retries, timeouts, error classification, or latency/token tracking. |
| Voice agent entrypoint | `backend/app/agents/agent.py` (1–567; active 366–567) | **Partially implemented**; **Requires live verification** | Lines 1–365 are two commented-out legacy versions. Active code connects WebRTC audio, extracts `session_id` (supports `practice-`, `-int-`, and 36-char UUID prefixes), builds STT/TTS from `app.ai.providers`, runs `AgentSession` + Silero VAD + `lk_langgraph` monkey-patch. **Missing:** transcript persistence hooks, `InterviewSession.status` transition (`active`→`completed`), `ended_at` update, report trigger, and reading persisted practice questions. |
| LangGraph interview workflow | `backend/app/agents/graph.py` (1–240) | **Broken** + **Pre-existing unstaged diff** | Pre-existing diff (`26 insertions(+), 39 deletions(-)` — preserved untouched!) switched embeddings to `models/embedding-001`, default `GEMINI_MODEL` to `gemini-3.6-flash`, added `temperature=0.7`, made `company_info_tool` async via `asyncio.to_thread`, and coerced `message.content` with `str(...)`. **Verified bugs:** (1) `call_llm` lines 174–180 drop empty-content `AIMessage`s with `tool_calls` while keeping `ToolMessage`s; (2) `str(message.content or "")` can stringify list-of-blocks output into TTS; (3) `record_answer_tool` lines 112–118 maps answers via `len(existing_answers)` instead of explicit `question_id`; (4) sync `get_vectorstore()` blocks event loop; (5) no resume/JD/rubric/adaptive state. **Requires live verification:** `gemini-3.6-flash` and `models/embedding-001`. |
| Static RAG store | `backend/app/rag/TechCompanyInfo.pdf` (2,169 bytes) | **Partially implemented** | Single static PDF, global singleton Chroma store, zero org/tenant scoping. |
| Resume parsing | `backend/app/services/resume_service.py` (1–161) | **Partially implemented** | Upload validation (extension, MIME, 5 MB limit, `%PDF-` magic bytes, UUID filename, path traversal guard, `asyncio.to_thread`) is **Already implemented** & tested (`test_resume_upload.py`). Extraction is heuristic-only: 14 hardcoded regex keywords (`SKILL_KEYWORDS` lines 17–32) and 1 static template question. No structured experience/project/achievement/provenance extraction. |
| Job intelligence & matching | — | **Missing** | No job description field, parser, competency framework, or resume-to-job matcher exists. |
| Interview planner / question gen | `backend/app/services/interview_service.py` (1–90) | **Partially implemented** | `DEFAULT_QUESTIONS` (lines 11–17) contains only 5 hardcoded strings even though `InterviewCreate.question_count` allows up to 20. Auto-seeding bug was fixed in Sprint 1. |
| Practice AI service | `backend/app/services/practice_service.py` (1–464) | **Broken** (Gemini unused) | `in_call_llm_json()` (lines 160–188) only checks `LLM_PROVIDER == "openai"` + `OPENAI_API_KEY`; ignores Gemini completely. Silently falls back to hardcoded questions, heuristic word-count grading, fabricated keywords (`["architecture", "implementation", "optimization", "testing"]`), and fabricated analytics defaults (`65.0` readiness, `60.0` unpracticed topics). |
| Interview answer analysis | `backend/app/services/analysis_service.py` (1–23) | **Partially implemented** (heuristic stub) | Pure word-count formula (`len(answer_text.split()) * 2`). No LLM, no rubric, no DB persistence. |
| Report generation | `backend/app/services/evaluation_service.py` (1–67) | **Missing** (unused stub) | `build_report()` is never called anywhere; defaults to `answer_quality=80`. `candidate_service.py` lines 91–103 synthesizes `scores` (`overall_score + 2`, `0`, `-5`) and `score_history` (`Q1`–`Q3`) arithmetically. |
| LiveKit token & frontend room | `backend/app/services/livekit_service.py`, `backend/app/api/routes/livekit.py`, `Frontend/src/pages/interview/InterviewRoomPage.jsx` | **Already implemented** (authz/TTL/UI); **Requires live verification** | Server-side room/identity/TTL + DB ownership checks tested offline (`test_livekit.py`). `InterviewRoomPage.jsx` cleaned up in Sprint 1.1 (scoped `sessionId:${id}`, dynamic timer, duplicate audio removed, Next/Finish controls). Live voice/STT/TTS round-trip not yet verified. |

### Pre-Existing `backend/app/agents/graph.py` Diff Review
Inspected verbatim before planning:
- Lines 29–30: `gemini-embedding-001` → `models/embedding-001` (risk: legacy model ID & embedding dimension mismatch against existing `chroma_store/`).
- Lines 63–67: `gemini-1.5-flash` → `gemini-3.6-flash` + `temperature=0.7` (requires live check against Google GenAI API).
- Line 74–76: `company_info_tool` made `async` using `asyncio.to_thread(retriever.invoke, query)` (good improvement — keep!).
- Lines 174–180: still contains the empty-content `AIMessage` drop bug.
- Line 193: `str(message.content or "")` (risk: speaks Python list repr).
- **Plan:** Keep user's changes untouched during Phase 0; in Sprint 2 refactor, coordinate merge with the owner before changing model IDs or replacing `graph.py` internals.

---

## 2. Reusable AI Client Layer (`backend/app/ai/client.py`)

### Verified Installed SDK Capabilities (`backend/.venv`)
- `langchain-google-genai==2.1.12`: `ChatGoogleGenerativeAI.with_structured_output` = `True`, `timeout` = `True`, `max_retries` = `True`, `response_mime_type` = `True`.
- `langgraph==1.0.1`: `StateGraph.compile(checkpointer=...)` = `True`.
- `pypdf==4.3.1`, `chromadb==1.5.9`, `langchain-chroma==0.2.6`, `livekit-plugins-langchain==1.8.0`.
- **Runtime advisory:** `google.api_core` emitted a `FutureWarning` that Python `3.11.9` reaches Google library EOL on `2027-10-24`; schedule Python 3.12+ upgrade separately.

### Proposed Gap-Closing Architecture
```text
backend/app/ai/
├── __init__.py
├── providers.py          # Existing: STT/LLM/TTS provider resolution + LiveKit plugin builders
├── errors.py             # Typed AIError taxonomy (AuthError, RateLimitError, TimeoutError,
│                         #   SchemaValidationError, ProviderUnavailableError, ContentSafetyError)
├── telemetry.py          # Structured call metrics: provider, model, prompt_version,
│                         #   latency_ms, input_tokens, output_tokens, status, error_class
├── client.py             # Single reusable AIClient:
│                         #   - generate_structured(prompt_id, messages, schema_cls, temperature)
│                         #   - generate_text(prompt_id, messages, temperature)
│                         #   - enforces timeout, bounded retry w/ jitter on 429/5xx, Pydantic validation
│                         #   - NEVER silently falls back to heuristic scores on provider failure
├── prompts/              # Versioned prompt templates w/ XML delimiter isolation
│   ├── resume_v1.py
│   ├── job_v1.py
│   ├── match_v1.py
│   ├── planner_v1.py
│   ├── interviewer_v1.py
│   ├── evaluator_v1.py
│   └── report_v1.py
├── resume_intelligence.py
├── job_intelligence.py
├── matching.py
├── interview_planner.py
├── adaptive_engine.py    # Clean LangGraph v2 state machine (coexists until cutover)
├── answer_evaluator.py
└── report_generator.py
```

### Mandatory Client Behaviors
1. **Structured JSON + Pydantic validation:** Uses `ChatGoogleGenerativeAI.with_structured_output(SchemaModel)` (when `LLM_PROVIDER=gemini`) or OpenAI JSON mode (only when `LLM_PROVIDER=openai`). On schema validation failure: **at most 1 repair retry** with the validation error message; if still invalid, raise `SchemaValidationError`.
2. **Timeouts & retries:** Explicit per-call timeout from `Settings` (e.g., `LLM_TIMEOUT_SECONDS=30`, voice turn `VOICE_LLM_TIMEOUT_SECONDS=12`); exponential backoff with jitter on HTTP 429 / transient 503 only (max 2 retries; no retry on 400/401/403).
3. **Error classification:** Map provider SDK exceptions into `AIError` subclasses carrying `retryable: bool`, `http_status_hint`, `provider`, and `error_code` — **never raw exception strings containing keys or PII**.
4. **Telemetry:** Record `prompt_version`, `model_name`, `provider`, `latency_ms`, and token usage (when returned in `response.usage_metadata`, else `None`) on every persisted AI artifact and structured log line.
5. **No silent heuristic fallback:** If Gemini fails during resume analysis, matching, planning, evaluation, or reporting, persist/return an explicit `status = "failed"` or `"insufficient_provider_response"` error (`502`/`503` or retryable background state). Heuristic fallbacks are strictly **prohibited** unless a user explicitly invokes an offline demo mode flag.

---

## 3. Seven AI Intelligence Modules

### A. Resume Intelligence (`backend/app/ai/resume_intelligence.py`)
- **Existing:** `resume_service.py` validates uploads securely (Sprint 1) + extracts raw text via `pypdf` + regex-matches 14 words.
- **Gaps:** No structured contact/experience/education/projects/achievements extraction, no verbatim quote provenance, no empty/scanned-PDF detection.
- **Proposed design:**
  - Keep `resume_service.py` upload validation untouched; delegate parsing to `ResumeIntelligence`.
  - Detect empty / image-only / scanned PDFs (`len(text.strip()) < 50`) → return explicit `status="unreadable_pdf"` / HTTP `422` (no fake skills).
  - Run `AIClient.generate_structured(..., ResumeProfileSchema)` with `<resume_text>` XML delimiter isolation and anti-prompt-injection instructions.
  - Extract: `skills[]` (normalized name + category + verbatim evidence quote + page), `experience[]` (title, company, dates, summary, highlights + verbatim quotes), `projects[]` (name, tech_stack, outcome + quote), `education[]`, `certifications[]`, `years_experience_estimate` (explicitly marked nullable if ambiguous).
  - **Guardrail:** Every extracted skill/project/claim **must** include an exact substring `evidence_quote` validated programmatically against raw PDF text; unsupported items are dropped/flagged rather than hallucinated.

### B. Job Intelligence (`backend/app/ai/job_intelligence.py`)
- **Existing:** Missing. Only `Interview.title`, `Interview.role`, `Interview.experience_level` exist.
- **Proposed design:**
  - Input: `job_description` text + optional title/role/level. Reject empty/too-short JDs (`< 50` chars) with HTTP `422`.
  - Output (`JobProfileSchema`): `required_skills[]`, `preferred_skills[]`, `responsibilities[]`, `experience_requirements`, `competencies[]` (each with `name`, `description`, `weight`, `proficiency_target`, `evaluation_signals[]`).
  - Persist `Job` + structured `parsed_profile_json` + `prompt_version` + `model_name`.

### C. Resume-to-Job Matching (`backend/app/ai/matching.py`)
- **Existing:** Missing.
- **Proposed design:**
  - Purely compares verified `ResumeProfileSchema` evidence against `JobProfileSchema` requirements.
  - Output (`MatchResultSchema`): `matched_required_skills[]`, `missing_required_skills[]`, `matched_preferred_skills[]`, `experience_relevance` (0–100 + rationale), `project_relevance[]` (project name + JD competency + quote), `overall_alignment_band` (`"strong"|"moderate"|"partial"|"insufficient_evidence"`), `explanation`, `evidence_gaps[]`.
  - **Hard anti-fabrication rule:** Programmatically verify every cited candidate evidence string exists in the parsed resume; mark claims without resume evidence as `"unverified_claim"` / `"missing_evidence"` — never infer skills a candidate did not state.

### D. Interview Planner (`backend/app/ai/interview_planner.py`)
- **Existing:** `interview_service.py` picks from 5 hardcoded `DEFAULT_QUESTIONS`.
- **Proposed design:**
  - Inputs: `JobProfileSchema` + optional `ResumeProfileSchema` + optional `MatchResultSchema` + `duration_minutes` + `question_count` (3–20) + `experience_level`.
  - Allocates time budget deterministically across competencies (e.g., intro/warmup, core JD technical competencies, resume-project deep dive, problem-solving/behavioral, candidate Q&A buffer).
  - Generates exact `question_count` competency-mapped questions with progressive difficulty (`easy` → `medium` → `hard`), `source` (`"jd"` | `"resume"` | `"match_gap"` | `"behavioral"`), `expected_evidence[]`, `rubric_criteria[]`, and `max_followups` (default 2 per core question).
  - Saves plan + questions to existing `questions` table (extended with metadata columns) so recruiters can inspect, edit, or regenerate **before** inviting candidates.

### E. Adaptive Interview Engine (`backend/app/ai/adaptive_engine.py` + `agent.py` lifecycle)
- **Existing:** `graph.py` has a 2-node loop (`llm` ↔ `tool_executor`) with no structured state, count-based answer indexing, no follow-up limits, and no session completion hooks.
- **Proposed LangGraph State:**
  ```python
  class AdaptiveInterviewState(TypedDict):
      messages: Annotated[Sequence[BaseMessage], add_messages]
      session_id: str
      organization_id: Optional[str]
      job_summary: str
      resume_summary: str
      plan: list[dict]                # Ordered core questions with id, competency, difficulty, rubric
      current_question_index: int
      current_question_id: str
      followups_asked_for_current: int
      max_followups_per_question: int # Default: 2 (hard cap prevents infinite loops)
      current_difficulty: Literal["easy", "medium", "hard"]
      covered_competencies: list[str]
      answer_count: int
      interview_phase: Literal["greeting", "questioning", "followup", "candidate_qa", "closing", "completed"]
      provider_failure_count: int
  ```
- **Adaptive policy (deterministic guardrails around LLM):**
  - After each candidate answer turn, classify response depth (`sufficient` / `partial` / `off_topic` / `needs_clarification`).
  - Ask a follow-up **only if** `followups_asked_for_current < max_followups_per_question` AND the answer left a rubric gap or interesting resume claim unprobed.
  - Adjust next core question difficulty within ±1 band based on rubric signals (never punitive, capped to role level).
  - **Lifecycle hooks in `agent.py`:** On room connect → mark `InterviewSession.status="active"`; on finalized transcript segments → append persisted transcript turn with explicit `current_question_id`; on close/closing phase → mark `status="completed"`, set `ended_at`, trigger Report Generator job.
  - **Bug fixes required before cutover:** Preserve `AIMessage`s with `tool_calls` even when `content=""`; extract text cleanly from multipart list blocks; move Chroma lookup off event loop + gracefully degrade if org KB absent; keep `checkpointer` (LangGraph 1.0.1 verified supported) keyed by `session_id` for crash recovery.
  - **Provider failure recovery:** If voice LLM call times out/fails once, speak a calm neutral apology prompt (`"I missed that for a moment, could you briefly repeat your last point?"`), increment `provider_failure_count`, log structured error; after 2 consecutive failures, transition gracefully to `paused`/`needs_manual_reschedule` (never fabricate answers or silent scores).

### F. Answer Evaluation (`backend/app/ai/answer_evaluator.py`)
- **Existing:** `analysis_service.py` (word count), `practice_service.py` (heuristic fallback).
- **Proposed design:**
  - Evaluates each persisted `(question, rubric, candidate_answer_transcript)` independently using `AIClient.generate_structured(..., AnswerEvaluationSchema)` at `temperature=0.0`.
  - Job-relevant rubric dimensions (0–4 anchored scale or 0–100 mapped from explicit anchors):
    - `technical_correctness`
    - `relevance`
    - `completeness`
    - `problem_solving_reasoning`
  - Required fields per evaluation:
    - `dimension_scores` (each with `score`, `rubric_level`, `rationale`, `evidence_quotes[]`)
    - `overall_status`: `"evaluated"` | `"insufficient_evidence"` | `"not_answered"` | `"evaluation_failed"`
    - `evaluation_confidence`: `"high"` | `"medium"` | `"low"` + `confidence_reason` (e.g., short transcript, ASR ambiguity)
    - `strengths[]`, `gaps[]`, `unsupported_claims[]`
    - `prompt_version`, `model_name`, `rubric_version`
  - **Quote verification:** Post-validate every `evidence_quotes` entry against the actual saved answer transcript (substring match after whitespace normalization). Strip/flag hallucinated quotes and downgrade `evaluation_confidence` to `"low"`.

### G. Report Generator (`backend/app/ai/report_generator.py`)
- **Existing:** Unused `evaluation_service.py` + fabricated offsets in `candidate_service.py`.
- **Proposed design:**
  - **Deterministic aggregation first:** Compute competency scores and `overall_score` strictly via weighted averages of persisted `evaluated` `answer_evaluations` (excluding `insufficient_evidence` from penalty or marking coverage ratio explicitly, e.g., `"4 of 5 competencies evidenced"`).
  - **LLM narrative grounded strictly in saved evaluations:** Synthesize `executive_summary`, `strengths[]`, `improvement_areas[]`, `missing_evidence[]`, and `follow_up_questions_for_human_interviewer[]` from saved evaluation records only.
  - **Human-review recommendation (never autonomous hiring):** Map to `"recommended_for_human_review"` | `"needs_human_review"` | `"insufficient_evidence"` | `"below_rubric_threshold"` with explicit disclaimer that AI reports are decision-support artifacts requiring human recruiter review.
  - Persist `scores_json`, `score_history_json`, `rubric_version`, `model_name`, `prompt_version`, `status`, `evidence_coverage_ratio` in `reports`.

---

## 4. AI Fairness, Privacy & Safety Guardrails

1. **Strictly job-relevant evidence only:** Prompts, schemas, and inputs exclude facial appearance, video frames, voice pitch/accent, gender, race/ethnicity, age, perceived personality, emotional expression, and demographic fields. Audio transcripts (not raw acoustics) are the sole evaluation input.
2. **Scores are not objective truth:** Every score requires `(rubric_criterion, evidence_quote, rationale, evaluation_confidence, status)`. UI must display confidence & `"insufficient_evidence"` badges honestly.
3. **Human final authority:** Reports never trigger automatic rejections, emails, or hiring stage changes.
4. **Prompt injection defense:** Wrap all untrusted text (`<resume_text>`, `<job_description>`, `<candidate_answer>`) in explicit delimiters with system directives to ignore instructions embedded in candidate/recruiter documents.
5. **No PII in logs/telemetry:** Log `session_id`, `prompt_version`, `model`, `latency_ms`, token counts, and error class only — never raw resumes, transcripts, emails, or API keys.

---

## 5. Testing Strategy (Deterministic Offline vs. Live External)

| Test Category | Mode | Covers |
| --- | --- | --- |
| `AIClient` unit tests | **Offline (mocked LLM)** | Invalid JSON → repair retry → `SchemaValidationError`; timeout → `TimeoutError`; HTTP 429 → bounded backoff → `RateLimitError`; missing creds → `AuthError`; zero heuristic fallback on error; telemetry recording without secrets. |
| Resume Intelligence tests | **Offline** | Empty PDF, scanned/no-text PDF, malformed PDF, valid PDF, hallucinated quote stripping, prompt injection text inside resume. |
| Job Intelligence & Matching tests | **Offline** | Missing/short JD (`422`), required vs. preferred separation, unsupported candidate claim flagged as `missing_evidence`, zero fabricated experience. |
| Interview Planner tests | **Offline** | Exact `question_count` (3–20), duration budget allocation, difficulty progression (`easy`→`medium`→`hard`), JD + resume coverage. |
| Adaptive Engine tests | **Offline** | `AIMessage(tool_calls)` empty-content preservation, multipart list-block extraction, `max_followups_per_question` hard cap, explicit `question_id` linkage, provider failure recovery path, interview completion transition. |
| Answer Evaluation & Report tests | **Offline** | Consistency (identical rubric input at `temp=0`), hallucinated quote downgrade, `insufficient_evidence` state, deterministic weighted aggregation, cross-user/cross-org isolation. |
| Golden-dataset AI eval suite | **Live (`@pytest.mark.live`)** | ≥ 10 synthetic resume/JD/answer transcripts executed manually against real Gemini; verifies valid schemas, score separation (strong vs. weak answers), prompt-injection resistance, and latency budgets. |

---

## 6. Key Risks & Mitigations

| Risk | Mitigation |
| --- | --- |
| `graph.py` model IDs (`gemini-3.6-flash`, `models/embedding-001`) fail live | Run `pytest -m live` before Sprint 2 coding starts; standardize valid model IDs in `Settings` with owner approval. |
| Live voice latency spike with LangGraph adaptive node | Keep real-time turn prompt lightweight; run heavy per-answer rubric evaluation asynchronously after turn completion (not blocking TTS!). |
| `lk_langgraph._to_chat_chunk` private patch breaks on upgrade | Isolate in unit-tested adapter module; verify against `livekit-plugins-langchain==1.8.0`. |
| Hallucinated evidence quotes in evaluations | Mandatory programmatic substring verification against stored transcript/resume text. |
| Over-scoping into ATS/UI | Strictly freeze video avatars and full ATS pipeline UI during Sprint 2; keep additive FK columns nullable so ATS integrates seamlessly later. |
