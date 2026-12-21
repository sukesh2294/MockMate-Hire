# Memory & Process Architecture Optimization

**Date:** 2026-12-21
**Scope:** Render OOM restarts (`exceeded its memory limit`), LiveKit worker capacity/blocking warnings, AI/DB resource lifecycle.

---

## 1. Confirmed Root Causes of OOM & Restarts

1. **Combined single-container process architecture + spawned job subprocesses:**
   - Render start command: `python -m app.agents.agent start & uvicorn main:app --host 0.0.0.0 --port $PORT`.
   - On Linux, `livekit-agents 1.8.0` defaults `job_executor_type` to `JobExecutorType.PROCESS` (`multiprocessing_context='spawn'`), spawning a brand-new Python subprocess per job.
   - Combined RSS with `uvicorn main:app` + worker parent + 1 job subprocess exceeded Render's **512 MB** limit on the very first session.
2. **Eager heavy import in worker parent (`app/agents/agent.py`):**
   - Top-level `from app.agents.graph import create_workflow` imported `chromadb`, `langgraph`, `langchain_chroma`, `langchain_google_genai`, and `pypdf` (+52.3 MB RSS) into the parent worker before any job arrived.
3. **Unbounded synchronous work on the event loop:**
   - `silero.VAD.load(...)` and `create_workflow(...)` (which calls synchronous `get_vectorstore()`) executed directly inside `async def my_agent`, triggering `event loop blocked` warnings and fresh ONNX session allocations per job.
4. **Missing session cleanup & concurrency cap:**
   - No `ctx.add_shutdown_callback(...)` calling `await session.aclose()` or releasing resources.
   - No cap on active concurrent jobs inside `request_fnc`.
   - `job_memory_warn_mb` defaulted to `1000` MB (never fired on a 512 MB container).
5. **Unbounded/repeated client initialization:**
   - `LangChainLLMBackend._build_model` recreated Google GenAI / OpenAI clients on every call and had no concurrency bound.
   - `practice_service.py` didn't reuse an `AIClient` (and didn't call Gemini at all).
   - `app/db/session.py` had no PostgreSQL pool bounds and `main.py` didn't call `await engine.dispose()` on shutdown.

---

## 2. Measured RSS Memory — Before vs After (Local `.venv`, Windows, Python 3.11.9)

| Metric | Before | After | Delta |
| --- | ---: | ---: | ---: |
| FastAPI (`uvicorn main:app`) | 97.2 MB | 97.2 MB | — |
| LiveKit worker parent (`import app.agents.agent`) | 208.6 MB | **156.3 MB** | **-52.3 MB (-25.1%)** |
| `app.agents.graph` loaded at worker import? | Yes | **No (`False`)** | Lazy-loaded |
| Job execution overhead (1 active job) | +229.6 MB (spawned `PROCESS`) | **~+73.3 MB** (`THREAD`, cached VAD + graph) | **~-156.3 MB** |
| **Estimated combined total (1 active job)** | **~535.4 MB (OOM on 512 MB)** | **~326.8 MB** | **~-208.6 MB (-39%)** |

> Note: Production Linux RSS differs slightly from local Windows measurements due to glibc/allocator differences and active audio buffers; monitor `rss_mb` via `/api/health/ready` and worker logs after deploying.

---

## 3. Process Architecture Recommendation

### Current Transition Option (Single 512 MB Render Service)
Keep temporarily only if budget forces a single service — now viable for **1 concurrent job** thanks to:
- `LIVEKIT_JOB_EXECUTOR=thread` (default)
- `LIVEKIT_MAX_CONCURRENT_JOBS=1`
- Lazy `graph.py` import & cached Silero VAD
- Optional `ENABLE_COMPANY_RAG=false` to skip ChromaDB completely if memory remains tight

### Recommended Production Architecture (Separate Services)
1. **Render Web Service (`mockmate-api`)**
   - Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/api/health/ready` (or `/api/health/ping`)
   - Typical idle RSS: ~97 MB (fits comfortably in 512 MB Starter)
2. **Render Background Worker (`mockmate-livekit-worker`)**
   - Start command: `python -m app.agents.agent start`
   - Recommended plan: 512 MB (`LIVEKIT_JOB_EXECUTOR=thread`, `LIVEKIT_MAX_CONCURRENT_JOBS=1`) or >=1 GB (`LIVEKIT_JOB_EXECUTOR=process`, `LIVEKIT_NUM_IDLE_PROCESSES=1`, `LIVEKIT_MAX_CONCURRENT_JOBS=2`)
   - Same backend repository & environment variables as the Web Service (minus `PORT` requirement)
   - Benefits: independent restarts, proper OS signal supervision, zero API downtime during worker spikes, no orphan processes from shell `&`.

---

## 4. Safeguards Implemented

- **`backend/app/core/config.py`**: Added validated `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_RECYCLE_SECONDS`, `LIVEKIT_JOB_EXECUTOR`, `LIVEKIT_NUM_IDLE_PROCESSES`, `LIVEKIT_LOAD_THRESHOLD`, `LIVEKIT_JOB_MEMORY_WARN_MB`, `LIVEKIT_JOB_MEMORY_LIMIT_MB`, `LIVEKIT_MAX_CONCURRENT_JOBS`, `ENABLE_COMPANY_RAG`, `AI_MAX_CONCURRENCY`.
- **`backend/app/agents/agent.py`**: Lazy `graph.py` import, thread-safe cached Silero VAD via `asyncio.to_thread`, `create_workflow` via `asyncio.to_thread`, `request_fnc` concurrency cap, `ctx.add_shutdown_callback` (`session.aclose()` + `gc.collect()` + slot release), safe `rss_mb` logging, startup-only config validation, dead commented code removed.
- **`backend/app/agents/graph.py`**: Thread-safe `_vectorstore_lock`, uses `settings.GEMINI_EMBEDDING_MODEL` & `settings.GEMINI_MODEL` (no hardcoded legacy/unsupported model names), respects `settings.ENABLE_COMPANY_RAG`, bounded voice LLM timeout.
- **`backend/app/ai/client.py`**: Bounded LRU cache (max 8 model instances) + per-event-loop `asyncio.Semaphore(settings.AI_MAX_CONCURRENCY)`.
- **`backend/app/db/session.py` & `backend/main.py`**: PostgreSQL pool bounds + `pool_pre_ping=True`, rollback on session error, `await engine.dispose()` on shutdown, removed duplicate `/api/health/ping`.
- **`backend/app/api/routes/health.py`**: Added `GET /api/health/ready` (`SELECT 1` + non-secret `rss_mb`).
