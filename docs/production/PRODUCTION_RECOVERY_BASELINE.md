# MockMate Hire 2.0 — Production Recovery Baseline Audit

**Date:** 2026-12-20
**Git HEAD at Start:** `63fed19` (with clean working tree prior to previous auth fix; auth fix files currently modified)

## 1. Git State & Pre-Existing Work

Files modified during the immediately preceding authentication fix:
- `Frontend/src/api/axios.js`
- `Frontend/src/components/system/BackendKeepAlive.jsx`
- `Frontend/src/hooks/useCurrentUser.js`
- `Frontend/src/routes/ProtectedRoute.jsx`
- `backend/tests/test_auth.py`
- `docs/production/PRODUCTION_AUTH_FAILURE_ROOT_CAUSE.md`

User's pre-existing `graph.py` logic was inspected via `git log -n 2 -p -- backend/app/agents/graph.py` before making any edits.

## 2. Measured Baseline Memory Footprint (Local `.venv`, Windows, Python 3.11.9)

| Component / Import Step | Measured RSS (MB) | Delta (MB) |
| --- | ---: | ---: |
| Python baseline | 17.2 | — |
| FastAPI + SQLAlchemy | 53.2 | +36.0 |
| **`uvicorn main:app` (full API import)** | **97.2** | **+44.0** |
| LiveKit worker baseline → `livekit.agents` | 119.6 | +102.4 |
| `+ livekit.plugins` (`silero`, `langchain`, `deepgram`, `cartesia`) | 155.8 | +36.2 |
| `+ import app.agents.graph` (`chromadb`, `langgraph`, `langchain_chroma`, `google-genai`, `pypdf`) | **208.6** | **+52.8** |
| `+ silero.VAD.load()` (ONNX Runtime model) | **229.6** | **+21.0** |

**Combined Render single-service footprint (API + worker + 1 spawned job subprocess):**
`97.2 + 208.6 + 229.6 = ~535.4 MB` → exceeds a 512 MB Render instance immediately on the first voice session.

## 3. Confirmed Issues Discovered

### Critical / High
1. **OOM Architecture:** Combined start command `python -m app.agents.agent start & uvicorn main:app --host 0.0.0.0 --port $PORT` plus Linux default `JobExecutorType.PROCESS` (`spawn`) pushes RSS past 512 MB when a single job starts.
2. **No Process Supervision:** Shell `&` provides no restart supervision, shutdown signal forwarding, or orphan prevention.
3. **Top-Level Heavy Import:** `app/agents/agent.py` imports `app.agents.graph` (ChromaDB + LangGraph + Google GenAI + pypdf = +52.8 MB) at module import time in the parent worker.
4. **Event Loop Blocking:** `silero.VAD.load()` and `create_workflow()` (which calls synchronous `get_vectorstore()`) run directly inside `async def my_agent`.
5. **Missing Session Cleanup:** `agent.py` registers no `ctx.add_shutdown_callback` / `session.aclose()` cleanup and enforces no active-job cap.
6. **Wrong Hardcoded Models in `graph.py`:** Hardcodes legacy `models/embedding-001` and unsupported fallback `gemini-3.6-flash` instead of centralized `Settings`.
7. **Broken Gemini Practice Service:** `practice_service.py`'s `in_call_llm_json()` only checks `LLM_PROVIDER == "openai"`, silently falling back to hardcoded questions/heuristics when `LLM_PROVIDER=gemini`.
8. **Fabricated Analytics Data:**
   - `GET /api/interviews/dashboard/activity` returns hardcoded Jan–Jun mock data.
   - `GET /api/interviews/dashboard/performance` returns hardcoded category scores.
   - `practice_service.get_candidate_practice_analytics()` returns fake scores when no sessions exist and fills unpracticed topics with fake `60.0`.
9. **Async Lazy-Load Bug:** `interview_service.create_interview()` returns `interview` after `db.refresh(interview)` without `selectinload(Interview.questions)`, risking `MissingGreenlet` in async SQLAlchemy.
10. **Orphaned Practice Sessions:** `POST /api/practice/start` commits `PracticeSession` before generating questions.
11. **307 Redirects:** Frontend calls `/interviews` and `/candidates` without trailing slash while backend registers `@router.get("/")` / `@router.post("/")`.

### Medium
12. **DB Engine Lifecycle:** No PostgreSQL pool bounds (`pool_size`, `max_overflow`, `pool_pre_ping`, `pool_recycle`) and no `await engine.dispose()` on FastAPI shutdown.
13. **Duplicate Route Registration:** `GET /api/health/ping` is registered on both `app` and `health.router`.
14. **Missing Readiness Check:** No `/api/health/ready` verifying DB connectivity.
15. **Frontend Upload Limit Mismatch:** `ResumeManagementPage.jsx` and `ResumeUpload.jsx` allow 10 MB while backend enforces 5 MB (`MAX_RESUME_SIZE_BYTES=5242880`).
16. **Frontend UX Gaps:** Raw `alert()` in `PracticeDashboardPage.jsx`; hardcoded `"Frontend Developer role"` in `CandidatePortalPage.jsx`; unpersisted fake save toast in `SettingsPage.jsx`; hardcoded `done: false` practice checklist item in `CandidateDashboardPage.jsx`.
17. **Orphaned Directory:** `backend/livekit-agent/` contains stale `.venv`, `.env.local`, and `chroma_store/` with no Python source files.

## 4. Database & Migration Baseline
- Migration `0001_baseline_existing_tables.py` and `0002_resume_versioning.py` are present and will be preserved untouched.
- Production database target (SQLite vs PostgreSQL/Supabase) cannot be confirmed locally because Render/Vercel dashboards are external; code supports both via `DATABASE_URL`.

## 5. Feature Inventory (Routes & Routers)
- **Public:** `/` (Landing), `/auth/login/*`, `/auth/signup/*`, `/not-found`
- **Candidate:** `/candidate/dashboard`, `/candidate/practice`, `/candidate/resume`, `/candidate/:id`, `/interview/:id`
- **Recruiter:** `/recruiter/dashboard`, `/recruiter/interviews`, `/recruiter/create-interview`, `/recruiter/candidates`, `/reports/:candidateId`, `/profile`, `/settings`
- **Backend Routers:** `/api/me`, `/api/health/*`, `/api/interviews/*`, `/api/candidates/*`, `/api/reports/*`, `/api/livekit/token`, `/api/practice/*`
