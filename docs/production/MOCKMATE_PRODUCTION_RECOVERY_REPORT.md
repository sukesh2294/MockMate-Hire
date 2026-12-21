# MockMate Hire 2.0 — Full Production Recovery Report

**Date:** 2026-12-21
**Scope:** Render OOM restarts, LiveKit worker capacity/event-loop blocking, AI/DB resource lifecycle, API reliability, and candidate/recruiter feature restoration.

---

## 1. Executive Summary

Confirmed root causes behind Render memory exhaustion restarts, LiveKit worker saturation/event-loop warnings, broken Gemini practice flows, fabricated dashboard/practice analytics, async lazy-load bugs, `307` redirects, and frontend mismatches have been **fixed locally and verified with automated tests and builds**.

- **Memory footprint reduced significantly:** LiveKit worker parent RSS dropped **208.6 MB → 156.3 MB (-52.3 MB / -25.1%)** by lazy-loading `app.agents.graph`. Switching the default job executor from Linux `PROCESS` (`spawn`) to `THREAD` with cached Silero VAD removes **~156–230 MB per job**, lowering estimated single-service peak (API + worker + 1 active job) from **~535.4 MB (OOM on 512 MB)** to **~326.8 MB**.
- **All checks green:** Backend `pytest -q` (**67 passed, 7 deselected**), `ruff check main.py app tests` (**All checks passed!**), `compileall` (exit 0); Frontend `npm run lint` (exit 0), `npm run build` (exit 0); `git diff --check` (exit 0).
- **Production deployment still pending:** Changes must be deployed to Render (ideally split into Web Service + Background Worker) and Vercel before live end-to-end verification.

---

## 2. Confirmed Root Causes

1. **OOM from combined API + LiveKit worker + spawned job subprocesses** on a 512 MB Render Web Service (`python -m app.agents.agent start & uvicorn main:app`).
2. **Eager heavy import in `app/agents/agent.py`:** Module-level import of `app.agents.graph` loaded ChromaDB, LangGraph, Google GenAI, and pypdf (+52.3 MB) into the parent worker process before any job ran.
3. **Synchronous event-loop blocking & missing cleanup in `app/agents/agent.py`:** `silero.VAD.load()` and `create_workflow()` (`get_vectorstore()`) executed synchronously inside `async def my_agent`, with no `ctx.add_shutdown_callback` / `session.aclose()` cleanup and no active-job cap.
4. **Hardcoded legacy/unsupported models in `app/agents/graph.py`:** Legacy `models/embedding-001` and unsupported fallback `gemini-3.6-flash` instead of centralized `Settings`.
5. **Practice service never called Gemini:** `practice_service.py`'s `in_call_llm_json()` only handled `LLM_PROVIDER == "openai"`, silently falling back to hardcoded questions and heuristic word-count scores when `LLM_PROVIDER=gemini`.
6. **Fabricated analytics data:** Hardcoded Jan–Jun activity and category scores in `interviews.py`, plus fake default readiness/topic scores in `practice_service.py`.
7. **Async lazy-load bug & orphan DB rows:** `interview_service.create_interview()` returned without `selectinload(Interview.questions)`; `POST /api/practice/start` committed `PracticeSession` before generating questions.
8. **`307 Temporary Redirect` noise:** Frontend called `/interviews` and `/candidates` without trailing slash while backend registered `@router.get("/")` / `@router.post("/")`.
9. **Frontend mismatches:** 10 MB client upload limit vs 5 MB backend limit; raw `alert()` in `PracticeDashboardPage.jsx`; hardcoded `"Frontend Developer role"` in `CandidatePortalPage.jsx`; unpersisted save toast in `SettingsPage.jsx`; hardcoded `done: false` practice checklist item in `CandidateDashboardPage.jsx`.

---

## 3. Evidence Supporting Each Root Cause

- Direct local `.venv` RSS measurements (Section 4–5).
- Production Render logs showing `GET /api/interviews 307`, `no warmed process available for job`, `worker is at full capacity`, `event loop blocked`, and instance restarts after `POST /api/practice/start` + `POST /api/livekit/token`.
- Source inspection of `agent.py`, `graph.py`, `practice_service.py`, `practice.py`, `interviews.py`, `interview_service.py`, `client.py`, `session.py`, `main.py`, `health.py`, and frontend pages/services.
- Previously passing offline test `test_interview_and_practice_read_switched_active_resume` actually tried to call Gemini once `practice_service` was wired to `AIClient` (confirming it previously never called Gemini at all!).

---

## 4. Memory Investigation Results

Measured directly via `psutil.Process().memory_info().rss` inside `backend/.venv` (Python 3.11.9, Windows):
- Python baseline: `17.2 MB`
- FastAPI + SQLAlchemy: `53.2 MB`
- Full `uvicorn main:app` import: `97.2 MB`
- `livekit.agents` import: `119.6 MB`
- `+ livekit.plugins` (`silero`, `langchain`, `deepgram`, `cartesia`): `155.8 MB`
- `+ app.agents.graph` (`chromadb`, `langgraph`, `langchain_chroma`, `google-genai`, `pypdf`): `208.6 MB`
- `+ silero.VAD.load()`: `229.6 MB`

---

## 5. Before / After Memory Measurements

| Metric | Before | After | Delta |
| --- | ---: | ---: | ---: |
| FastAPI (`uvicorn main:app`) | 97.2 MB | 97.2 MB | 0.0 MB |
| LiveKit worker parent (`import app.agents.agent`) | 208.6 MB | **156.3 MB** | **-52.3 MB (-25.1%)** |
| `app.agents.graph` loaded at worker import? | `True` | **`False`** | Lazy-loaded |
| Estimated 1-job overhead | +229.6 MB (`PROCESS` spawn) | ~+73.3 MB (`THREAD`, cached VAD/graph) | ~-156.3 MB |
| **Estimated single-service total (1 active job)** | **~535.4 MB (>512 MB OOM)** | **~326.8 MB** | **~-208.6 MB (-39%)** |

> Local measurements are on Windows; Linux glibc RSS in Render may vary. Monitor `rss_mb` via `GET /api/health/ready` and worker logs after deploy.

---

## 6. Process Architecture Findings

- Shell backgrounding (`python -m app.agents.agent start & uvicorn main:app ...`) has no restart supervision, no clean signal forwarding, and doubles memory pressure on a single 512 MB service.
- Full details and recommended split architecture are documented in [MEMORY_AND_PROCESS_OPTIMIZATION.md](file:///c:/Users/sukes/OneDrive/Desktop/IIT%20PATNA/HackN/MockMate%20Hire/docs/production/MEMORY_AND_PROCESS_OPTIMIZATION.md).

---

## 7. LiveKit Findings & Fixes

- Added `request_fnc` enforcing `LIVEKIT_MAX_CONCURRENT_JOBS` (default `1`) so overload rejects cleanly instead of triggering OOM restarts.
- Switched default `LIVEKIT_JOB_EXECUTOR` to `thread` (opt-in `process` for dedicated >=1 GB workers).
- Lowered `job_memory_warn_mb` default from `1000` to `350` MB and `load_threshold` default to `0.85`.
- Lazy-loaded `graph.py` and cached `silero.VAD` behind locks; moved both off the event loop via `asyncio.to_thread(...)`.
- Added `ctx.add_shutdown_callback(...)` calling `await session.aclose()`, `gc.collect()`, and slot release on disconnect/error/cancellation.
- Bounded initial greeting reply with `asyncio.wait_for(..., timeout=30.0)`.
- Validated startup config once at worker boot rather than per job.
- Removed 300+ lines of dead commented-out duplicate agent implementations.

---

## 8. AI Lifecycle Findings & Fixes

- **`backend/app/ai/client.py`:** Added bounded per-event-loop `asyncio.Semaphore(settings.AI_MAX_CONCURRENCY)` and bounded LRU cache (max 8 entries) for LangChain model client instances inside `LangChainLLMBackend`.
- **`backend/app/agents/graph.py`:** Added thread-safe `_vectorstore_lock`, switched embeddings to `settings.GEMINI_EMBEDDING_MODEL` (`gemini-embedding-001`), removed unsupported `gemini-3.6-flash` fallback, added `ENABLE_COMPANY_RAG` guard, and configured `VOICE_LLM_TIMEOUT_SECONDS`.
- **`backend/app/services/practice_service.py`:** Wired both question generation and answer evaluation to centralized `AIClient` (supports Gemini and OpenAI); removed silent heuristic fallback scoring; removed fabricated default analytics scores.
- **`backend/app/api/routes/practice.py`:** Generates questions before committing `PracticeSession` (no orphan DB rows on AI failure); maps `AIConfigurationError` / `AIError` to HTTP `503` with safe user-facing messages.

---

## 9. Backend Fixes

- `backend/app/core/config.py`: Validated DB pool, LiveKit runtime, `ENABLE_COMPANY_RAG`, and `AI_MAX_CONCURRENCY` settings.
- `backend/app/db/session.py`: PostgreSQL-only pool tuning (`pool_size`, `max_overflow`, `pool_recycle`, `pool_pre_ping=True`) + rollback-on-error in `get_db()`.
- `backend/main.py`: Safe startup `rss_mb` logging, `await engine.dispose()` on shutdown, removed duplicate `@app.get("/api/health/ping")`.
- `backend/app/api/routes/health.py`: Added `get_process_rss_mb()` and `GET /api/health/ready` (`SELECT 1` + non-secret status/RSS).
- `backend/app/services/interview_service.py`: Fixed `create_interview()` to re-query with `selectinload(Interview.questions)` (eliminates async `MissingGreenlet`).
- `backend/app/api/routes/interviews.py`: Replaced hardcoded mock `/dashboard/activity` and `/dashboard/performance` with real DB aggregations (returning `[]` when empty).
- `backend/.env.example`: Documented all new optional non-secret runtime variables.

---

## 10. Frontend Fixes

- `Frontend/src/services/api/interviewService.js`: Updated `GET`/`POST` to `/interviews/` (eliminates `307` redirects).
- `Frontend/src/services/api/candidateService.js`: Updated `GET` to `/candidates/` (eliminates `307` redirects).
- `Frontend/src/pages/candidate/ResumeManagementPage.jsx` & `Frontend/src/components/interview/ResumeUpload.jsx`: Aligned upload cap to `5 MB` (matching backend `MAX_RESUME_SIZE_BYTES`).
- `Frontend/src/pages/candidate/PracticeDashboardPage.jsx`: Replaced raw `alert()` with `useToast()`.
- `Frontend/src/pages/candidate/CandidateDashboardPage.jsx`: Practice checklist item now reflects real `practiceService.getPracticeHistory()` state.
- `Frontend/src/pages/candidate/CandidatePortalPage.jsx`: Loads actual interview title/role via `interviewService.getInterviewById(id)` and blocks starting invalid/inactive interviews.
- `Frontend/src/pages/recruiter/SettingsPage.jsx`: Persists workspace preferences to `localStorage` and clearly labels them as browser-local settings.
- `Frontend/src/components/practice/PracticeAnalytics.jsx`: Clean honest empty states when `overall_readiness` is `0` or topic/strength/weakness lists are empty.

---

## 11. Feature-by-Feature Verification Matrix

Statuses reflect actual verification performed (offline/mocked vs live production).

| Feature | Status | Notes |
| --- | --- | --- |
| Clerk Auth & `/api/me` Verification | PARTIAL | Verified in offline tests + Vite build + prior auth fix; pending live Vercel redeploy check. |
| Health Ping & Readiness (`/api/health/ping`, `/api/health/ready`) | PASS | Verified via FastAPI integration tests. |
| Candidate Dashboard | PARTIAL | Code fixed (`practiceHistory` checklist, `/interviews/`), lint/build pass; live browser E2E not tested. |
| Resume Upload & Versioning (5 MB, activate, history) | PASS | Full backend auth/concurrency/versioning test suite passing; frontend cap aligned to 5 MB. |
| Interview Creation (`POST /api/interviews/`) | PASS | Eager-load regression test passes; trailing slash aligned. |
| Interview Listing (`GET /api/interviews/`) | PASS | Verified in backend tests; `307` eliminated on frontend. |
| Recruiter Dashboard Stats & Charts | PASS | Hardcoded mock activity/performance replaced with real SQL aggregations (`[]` when empty). |
| Practice Start & Evaluate (AI Engine) | PARTIAL | Verified with mocked `AIClient` (Gemini/OpenAI) + `503` failure path (no fake scores, no orphans); live Gemini key check not run in default offline suite. |
| Practice Analytics | PASS | Fabricated defaults removed; empty-state verified. |
| Quizzes & Flashcards | PASS | Static bank served from `/api/practice/quizzes` behind auth. |
| LiveKit Token Issuing & Ownership | PASS | Backend authorization & identity tests pass. |
| LiveKit Voice Session (STT/LLM/TTS/TurnDetector) | PARTIAL | Lazy import, cached VAD, thread executor, `request_fnc` cap & shutdown cleanup implemented and unit-tested; live WebRTC voice session requires Render deploy + live credentials. |
| Candidate Portal (`/candidate/:id`) | PARTIAL | Now loads real interview role/title instead of hardcoded text; live browser E2E not tested. |
| Candidate Report (`/reports/:candidateId`) | PARTIAL | Backend ownership & retrieval tests pass; `scores`/`score_history` breakdown is still derived from `overall_score` until per-question rubric storage is added. |
| Recruiter Settings (`/settings`) | PARTIAL | Clearly persisted in browser `localStorage`; server-side settings persistence not yet implemented. |
| Production Deployment & E2E (Render + Vercel) | NOT TESTED | Requires manual push/redeploy and live smoke tests. |

---

## 12. Test Results

### Backend (`backend/.venv`)
- `pytest -q`: **`67 passed, 7 deselected, 3 warnings in 35.09s`** (7 live tests intentionally deselected by default).
- `ruff check main.py app tests`: **`All checks passed!`**
- `python -m compileall -q main.py app`: **exit code 0**

### Frontend (`Frontend/`)
- `npm run lint`: **exit code 0** (0 errors)
- `npm run build`: **exit code 0** (`vite build` built in `3.68s`)

### Git Checks
- `git diff --check`: **exit code 0** (no whitespace errors)

---

## 13. Files Modified & Created

**Backend:**
- `backend/main.py`
- `backend/app/core/config.py`
- `backend/app/db/session.py`
- `backend/app/api/routes/health.py`
- `backend/app/api/routes/interviews.py`
- `backend/app/api/routes/practice.py`
- `backend/app/agents/agent.py`
- `backend/app/agents/graph.py`
- `backend/app/ai/client.py`
- `backend/app/services/interview_service.py`
- `backend/app/services/practice_service.py`
- `backend/.env.example`
- `backend/tests/test_recovery_and_lifecycle.py` (new)
- `backend/tests/test_resume_versioning_audit.py`

**Frontend:**
- `Frontend/src/services/api/interviewService.js`
- `Frontend/src/services/api/candidateService.js`
- `Frontend/src/components/interview/ResumeUpload.jsx`
- `Frontend/src/components/practice/PracticeAnalytics.jsx`
- `Frontend/src/pages/candidate/CandidateDashboardPage.jsx`
- `Frontend/src/pages/candidate/CandidatePortalPage.jsx`
- `Frontend/src/pages/candidate/PracticeDashboardPage.jsx`
- `Frontend/src/pages/candidate/ResumeManagementPage.jsx`
- `Frontend/src/pages/recruiter/SettingsPage.jsx`

**Docs:**
- `docs/production/PRODUCTION_RECOVERY_BASELINE.md` (new)
- `docs/production/MEMORY_AND_PROCESS_OPTIMIZATION.md` (new)
- `docs/production/MOCKMATE_PRODUCTION_RECOVERY_REPORT.md` (new — this file)

*(Earlier auth-fix changes remain intact in `Frontend/src/api/axios.js`, `BackendKeepAlive.jsx`, `useCurrentUser.js`, `ProtectedRoute.jsx`, `backend/tests/test_auth.py`, and `docs/production/PRODUCTION_AUTH_FAILURE_ROOT_CAUSE.md`.)*

---

## 14. Dependencies Added or Removed

**None.** Zero new Python or npm dependencies were added or removed.

---

## 15. Security Considerations

- No secrets, JWTs, API keys, resume contents, or candidate PII logged or committed.
- Untrusted resume text and candidate answers are explicitly marked as data in `practice_service.py` prompts.
- Authentication, role checks, ownership checks, and fail-closed error handling are preserved unchanged.
- `GET /api/health/ready` exposes only non-secret status, environment name, DB check, and process RSS MB.
- Server-side `MAX_RESUME_SIZE_BYTES` (5 MB) remains enforced; frontend now matches.

---

## 16. Remaining Issues & Technical Debt

- **`backend/livekit-agent/`** orphaned directory (stale `.venv`, `.env.local`, `chroma_store`) still exists locally — left untouched to preserve user files; archive/delete manually after confirming Render does not reference it.
- **`candidate_service.get_candidate_report()`** derives dimension `scores` and `score_history` from `overall_score` until Sprint 2 persists per-question rubric evaluations.
- **`SettingsPage.jsx`** uses browser-local storage until a backend workspace-settings model/API is added.
- **Database migrations:** Verify production `DATABASE_URL` points to PostgreSQL/Supabase with `0002_resume_versioning.py` applied before running heavy concurrent traffic.
- **Python 3.11 EOL notice:** `google.api_core` emits a `FutureWarning` noting Python 3.11 support ends 2027-10-24 (plan upgrade to 3.12+).
- **Large frontend bundle warning:** Vite reports `AvatarStateManager` (~521 KB) and `index` (~511 KB) chunks above 500 KB (non-blocking).

---

## 17. Render Deployment Instructions

### Option A — Recommended: Separate Services
1. **Web Service (`mockmate-api`)**
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Health Check Path: `/api/health/ready`
2. **Background Worker (`mockmate-livekit-worker`)**
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python -m app.agents.agent start`
   - Same env vars as Web Service. Start with `LIVEKIT_JOB_EXECUTOR=thread`, `LIVEKIT_MAX_CONCURRENT_JOBS=1` on 512 MB (or `process` + `LIVEKIT_NUM_IDLE_PROCESSES=1` on >=1 GB).

### Option B — Temporary Single 512 MB Service
Keep `python -m app.agents.agent start & uvicorn main:app --host 0.0.0.0 --port $PORT` **only temporarily** with:
- `LIVEKIT_JOB_EXECUTOR=thread`
- `LIVEKIT_NUM_IDLE_PROCESSES=0`
- `LIVEKIT_MAX_CONCURRENT_JOBS=1`
- `ENABLE_COMPANY_RAG=false` (optional extra memory headroom if still tight)

---

## 18. Vercel Deployment Instructions

1. Deploy latest `Frontend/` commit.
2. Confirm Vercel environment variable **`VITE_API_URL`** is set to `https://mockmate-hire.onrender.com/api` (no trailing slash).
3. Smoke-test login, dashboard refresh, resume upload (<5 MB), practice start/evaluate, and interview room connection.

---

## 19. Required Environment Variable Names (No Secret Values)

**Backend (Render):**
- Core: `PROJECT_NAME`, `ENVIRONMENT`, `DATABASE_URL`
- Auth: `CLERK_JWK_URL`, `CLERK_ISSUER`, `CLERK_AUDIENCE` (optional), `CLERK_JWKS_TTL_SECONDS`
- CORS: `ALLOW_ORIGINS`, `ALLOW_ORIGIN_REGEX` (optional for Vercel previews)
- LiveKit: `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `LIVEKIT_TOKEN_TTL_MINUTES`
- LiveKit Tuning: `LIVEKIT_JOB_EXECUTOR`, `LIVEKIT_NUM_IDLE_PROCESSES`, `LIVEKIT_LOAD_THRESHOLD`, `LIVEKIT_JOB_MEMORY_WARN_MB`, `LIVEKIT_JOB_MEMORY_LIMIT_MB`, `LIVEKIT_MAX_CONCURRENT_JOBS`, `ENABLE_COMPANY_RAG`
- DB Pool: `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_RECYCLE_SECONDS`
- AI Providers: `STT_PROVIDER=deepgram`, `LLM_PROVIDER=gemini`, `TTS_PROVIDER=cartesia`, `TTS_FALLBACK_PROVIDER=deepgram`
- AI Keys & Models: `GOOGLE_API_KEY` (or `GEMINI_API_KEY`), `GEMINI_MODEL=gemini-3.5-flash-lite`, `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`, `DEEPGRAM_API_KEY`, `DEEPGRAM_STT_MODEL`, `DEEPGRAM_TTS_MODEL`, `CARTESIA_API_KEY`, `CARTESIA_MODEL`, `CARTESIA_VOICE_ID`
- AI Bounds: `LLM_TIMEOUT_SECONDS`, `VOICE_LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `LLM_RETRY_BACKOFF_SECONDS`, `AI_MAX_CONCURRENCY`
- Storage: `RESUME_STORAGE_DIR`, `MAX_RESUME_SIZE_BYTES`

**Frontend (Vercel):**
- `VITE_API_URL` (must end in `/api`)
- `VITE_CLERK_PUBLISHABLE_KEY`

---

## 20. Final Production Readiness Assessment

**READY FOR STAGING/PRODUCTION DEPLOY — PENDING LIVE VERIFICATION.**

Code-level memory optimizations, LiveKit blocking/cleanup fixes, real Gemini practice wiring, real dashboard aggregations, `307` fixes, upload limit alignment, and regression tests are all complete and passing locally. Do not declare production fully recovered until after deploying to Render + Vercel and confirming:
1. `GET /api/health/ready` returns `200 OK` with steady `rss_mb`.
2. Zero Render OOM restarts during concurrent API + live voice practice/interview sessions.
3. No `GET /api/interviews 307` redirects in Render logs.
4. End-to-end live candidate & recruiter flows succeed with real Clerk, PostgreSQL, Gemini, Deepgram, Cartesia, and LiveKit credentials.
