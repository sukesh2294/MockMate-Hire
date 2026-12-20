# MockMate Hire 2.0 — Project Architecture Audit (Phase 0)

**Audit date:** 2026-12-20  
**Mode:** Read-only repository audit (no application code, schemas, or files modified)  
**Scope:** Repository structure, entry points, backend architecture, frontend architecture, dependencies, module coupling, README vs. reality verification.

---

## 1. Executive Summary

MockMate Hire is a single-monorepo web application with a React 19 + Vite frontend (`Frontend/`), a FastAPI + async SQLAlchemy backend (`backend/`), and an embedded LiveKit voice-agent worker (`backend/app/agents/`). The foundation is clean and compact enough to evolve incrementally into MockMate Hire 2.0 without rewriting or splitting into microservices.

However, the Phase 0 audit uncovered **verified runtime bugs**, **large blocks of dead/commented code**, **drifted duplicate artifacts** (`backend/livekit-agent/`), **incomplete layering** (empty `repositories/`, `evaluation/`, `storage/`, `scripts/` directories), **critical frontend/backend schema mismatches (snake_case vs. camelCase)**, and **significant discrepancies between `README.md` and actual code**.

### Pre-existing Working Tree Note
Before this audit began, `git status --short` reported one pre-existing unstaged modification:
- `M backend/app/agents/graph.py` (switched default embeddings from `gemini-embedding-001` to `models/embedding-001`, default `GEMINI_MODEL` from `gemini-1.5-flash` to `gemini-3.6-flash`, added `temperature=0.7`, made `company_info_tool` async via `asyncio.to_thread`, tightened system prompt, and changed `message.content` coercion).

---

## 2. Verified Technology Stack (Actual vs. Expected)

| Layer | Expected | Verified in Repo | Status / Notes |
| --- | --- | --- | --- |
| Frontend framework | React 19 + Vite | `react@^19.2.6`, `vite@^8.0.12`, Tailwind v4 (`@tailwindcss/vite@^4.3.0`) | Verified (`Frontend/package.json`). |
| Frontend routing / state | React Router + React Query | `react-router-dom@^7.17.0`, `@tanstack/react-query@^5.101.0`, `axios@^1.17.0` | Verified; React Query v5 only used in `useCurrentUser.js`, and `queryClient.js` still uses deprecated v4 `cacheTime`. |
| Backend framework | FastAPI + Python | Python `3.11.9`, `fastapi==0.111.1`, `uvicorn==0.23.2` installed | **Drift:** `requirements.txt` specifies `uvicorn[standard]>=0.30.1`, but `0.23.2` is installed in `.venv`. |
| ORM / Validation | SQLAlchemy + Pydantic | `sqlalchemy==2.0.41` (async), `pydantic==2.11.0`, `pydantic-settings==2.10.0` | Verified. `email-validator==2.3.0` is installed transitively but missing from `requirements.txt` despite `EmailStr` usage. |
| Database | SQLite local / PostgreSQL prod | `aiosqlite==0.20.0`, `asyncpg==0.27.0` installed; `psycopg2-binary` **NOT installed** | **Drift:** `requirements.txt` asks for `asyncpg>=0.29.0` and `psycopg2-binary>=2.9.9`. Local `MockMate.db` is SQLite. |
| Auth | Clerk | `@clerk/clerk-react@^5.61.8`, backend JWKS verification via `python-jose==3.3.0` + `httpx==0.28.1` | Verified; critical JWT/role security issues documented in `SECURITY_AND_RELIABILITY_AUDIT.md`. |
| Realtime | LiveKit | `livekit-client@^2.19.2`, `@livekit/components-react@^2.9.21`, `livekit-api==1.2.1`, `livekit-agents==1.8.0` | Verified. |
| STT | Deepgram | `deepgram.STT(model="nova-3")` in `backend/app/agents/agent.py` | Verified; falls back to LiveKit `inference.STT("deepgram/nova-3")` if `DEEPGRAM_API_KEY` missing. |
| LLM | Gemini | `langchain-google-genai==2.1.12`, `langgraph==1.0.1` in `backend/app/agents/graph.py` | Verified for live agent only. **`practice_service.py` ignores `GOOGLE_API_KEY`/`GEMINI_API_KEY` and only calls OpenAI (`gpt-4o-mini`).** |
| TTS | Cartesia | `agent.py` **uses Deepgram TTS (`aura-helios-en`) when `DEEPGRAM_API_KEY` is set** | **Mismatch with README:** Cartesia is only a fallback when `DEEPGRAM_API_KEY` is absent, and ignores `CARTESIA_MODEL` / `CARTESIA_VOICE_ID`. |
| RAG | Chroma | `chromadb==1.5.9`, `langchain-chroma==0.2.6`, single static 2 KB PDF (`TechCompanyInfo.pdf`) | Verified; duplicated vectorstore exists in `backend/livekit-agent/chroma_store/`. |
| Testing / Lint / Migrations | Unknown | `pytest`, `ruff`, `alembic` are **NOT installed**; no test files exist | Verified. |

---

## 3. Repository Structure & Entry Points

### Actual Entry Points
| Component | Entry Point | How Run |
| --- | --- | --- |
| FastAPI API | `backend/main.py` (`app`) | `uvicorn main:app --reload --port 8000` (from `backend/`) |
| LiveKit AI Agent | `backend/app/agents/agent.py` (`cli.run_app(WorkerOptions(...))`) | `python -m app.agents.agent dev` (from `backend/`) |
| Frontend SPA | `Frontend/index.html` → `Frontend/src/main.jsx` → `Frontend/src/App.jsx` | `npm run dev` / `npm run build` (from `Frontend/`) |
| CI Workflow | `.github/workflows/ci.yml` | Runs `npm ci && npm run build` and `python -m py_compile main.py` only |

### Empty, Duplicated, Obsolete, or Unused Files & Directories
| Path | Status | Details (Verified) |
| --- | --- | --- |
| `backend/livekit-agent/` | **Duplicated / Obsolete** | Contains `.venv/`, `.env.local`, `pyproject.toml`, `uv.lock`, and a second `chroma_store/` (`chroma.sqlite3`, 270 KB) — **zero Python source files**. Dependency pins (`livekit-agents~=1.5`, `livekit-plugins-langchain~=1.1`, `langchain>=1.3.4`, `pypdf>=6.13.1`) diverge sharply from `backend/requirements.txt`. |
| `backend/app/rag/chroma_store/` & `backend/livekit-agent/chroma_store/` | **Duplicated / Committed artifacts** | Two separate Chroma SQLite + HNSW binary indexes committed to git. |
| `backend/app/evaluation/` | **Empty directory** | 0 files. README implies active evaluation architecture. |
| `backend/app/repositories/` | **Empty directory** | 0 files. README lists it as the data access layer. |
| `backend/app/storage/` | **Empty directory** | 0 files (uploads go to `backend/storage/resumes/`). |
| `backend/scripts/` | **Empty directory** | 0 files. |
| `backend/KMS/logs/` | **Empty log dir** | Only 1 subdirectory, no files observed. |
| `backend/scratch/` | **Manual scratch scripts (tracked)** | `test_gemini.py`, `test_livekit_fix.py`, `test_plugins.py` tracked in git. |
| `backend/app/services/evaluation_service.py` | **Unused** | `build_report()` and helpers are never imported or called anywhere in `backend/app` or `Frontend/src`. |
| `Frontend/public/mockmate-icon.jpeg` & `Frontend/public/MockMate_icon.jpeg` & `Frontend/src/assets/MockMate_icon.jpeg` | **Duplicated assets** | Three copies of the brand icon (case-sensitive filename difference creates Linux/Vercel drift risk). |
| `Frontend/src/components/interview/AnalysisPanel.jsx`, `AvatarControls.jsx` | **Unused in active room** | Imported in `InterviewRoomPage.jsx` but unused after commenting out v1; triggers ESLint `no-unused-vars` errors. |
| `Frontend/src/assets/react.svg`, `vite.svg`, `hero.png` | **Template leftovers** | Likely unused Vite scaffold assets (assumption: verify via grep before deleting). |
| `Frontend/src/services/mockData.js` | **Partially active mock** | Still imported by `LandingPage.jsx` and `CandidateDashboardPage.jsx`; recruiter mocks remain unused in the file. |
| `backend/main.py` lines 1–38 | **Commented-out code** | ~43% of file is commented-out previous setup. |
| `backend/app/agents/agent.py` lines 1–355 | **Commented-out code** | ~62% of file is two commented-out previous versions. |
| `Frontend/src/pages/interview/InterviewRoomPage.jsx` lines 1–536 | **Commented-out code** | ~53% of file is a commented-out previous version. |
| `Frontend/src/hooks/useCurrentUser.js` lines 1–24 | **Commented-out code** | Previous React Query v4 hook kept as comments. |
| `backend/app/core/config.py`, `backend/app/api/routes/health.py` | **Legacy branding** | Still labeled `"Virento Hire API"` and `"Virento Hire backend is running"`. |

---

## 4. Module Dependencies & Coupling

### Backend Dependency Flow (Current)
```text
main.py
 └── app/api/routes/__init__.py
      ├── health.py
      ├── auth.py ──────────► deps.py ──► auth_service.py ──► models/user.py, core/config.py
      ├── interviews.py ────► interview_service.py, analysis_service.py, models/* (direct DB queries!)
      ├── candidates.py ────► candidate_service.py, resume_service.py, models/resume.py (direct DB query!)
      ├── reports.py ───────► candidate_service.py
      ├── livekit.py ───────► livekit_service.py
      └── practice.py ──────► practice_service.py, models/practice.py (direct DB query!)

app/agents/agent.py (separate worker process)
 ├── app/agents/graph.py ───► app/db/session.py (lazy import inside tool), app/models/*, chroma_store
 ├── app/db/session.py (lazy import)
 └── app/services/practice_service.py (lazy import of DOMAIN_QUESTIONS_FALLBACK)
```

- **Circular dependencies:** No module-level import cycles exist currently; however, `agent.py` and `graph.py` rely on lazy imports inside functions to access `app.db.session` and `app.services.practice_service`.
- **Tight coupling:** Route handlers (`interviews.py`, `candidates.py`, `practice.py`) directly execute SQLAlchemy queries and bypass services. The agent worker directly imports ORM session factories and mutates DB tables inside LLM tool closures.

---

## 5. Detailed Architecture Findings

### ARCH-01: Missing Imports Cause Runtime `NameError` in Recruiter Dashboard Routes
- **File path:** `backend/app/api/routes/interviews.py` (lines 148–323)
- **Relevant functions:** `get_dashboard_stats_endpoint`, `get_recent_interviews_endpoint`, `get_recent_candidates_endpoint`, `get_interview_candidates_endpoint`, `get_ranking_endpoint`
- **Current implementation:** Calls `func.count(...)`, `func.avg(...)`, and references `User` without importing either symbol. Confirmed via AST check.
- **Problem or limitation:** All 5 recruiter dashboard endpoints fail with `NameError` at runtime when invoked.
- **Severity:** **Critical**
- **Recommended change:** Import `func` from `sqlalchemy` and `User` from `app.models.user`; move all dashboard SQL queries out of the route file into a dedicated service/repository.
- **Dependencies:** None.
- **Test required:** FastAPI `TestClient`/async API integration tests calling all 5 dashboard endpoints against seeded SQLite test DB.

### ARCH-02: Missing Imports Cause Runtime `NameError` in Candidate & Report Services
- **File path:** `backend/app/services/candidate_service.py` (lines 19–22, 60–65)
- **Relevant functions:** `list_candidates`, `get_candidate_report`
- **Current implementation:** References `InterviewSession` and `Interview` without importing them. Confirmed via AST check.
- **Problem or limitation:** `GET /api/candidates/` and `GET /api/reports/{candidate_id}` raise `NameError` at runtime.
- **Severity:** **Critical**
- **Recommended change:** Import `Interview` and `InterviewSession` from `app.models.*`; replace the N+1 loop in `list_candidates` with a single aggregated/subquery SQL statement.
- **Dependencies:** ARCH-03 (fix `ReportRead` schema at the same time).
- **Test required:** Unit + API tests for `GET /api/candidates/` and `GET /api/reports/{candidate_id}` with 0, 1, and multiple candidates/sessions.

### ARCH-03: `ReportRead` Pydantic Schema Rejects Valid Service Output
- **File path:** `backend/app/schemas/report.py` (line 16), `backend/app/services/candidate_service.py` (lines 91–95)
- **Relevant class/function:** `ReportRead.score_history`, `get_candidate_report`
- **Current implementation:** `score_history: List[Dict[str, int]]`, while `candidate_service.py` passes `{"question": "Q1", "score": ...}` where `"Q1"` is a `str`.
- **Problem or limitation:** Verified via Python test: raises Pydantic `ValidationError` (`int_parsing` error on `"Q1"`), causing HTTP 500 on every report request.
- **Severity:** **Critical**
- **Recommended change:** Define a typed `ScoreHistoryItem(BaseModel)` with `question: str` and `score: int` (or `float`), and standardize field names (snake_case) across backend and frontend.
- **Dependencies:** FE-01 (update `ReportsPage.jsx` contract).
- **Test required:** Schema unit test + `GET /api/reports/{candidate_id}` contract test.

### ARCH-04: Frontend/Backend Field Naming Mismatches Break Recruiter & Candidate UI
- **File paths:**
  - `Frontend/src/pages/recruiter/DashboardPage.jsx` (lines 20–24, 108, 138)
  - `Frontend/src/pages/recruiter/ReportsPage.jsx` (lines 45, 70, 74, 135)
  - `Frontend/src/pages/recruiter/InterviewsPage.jsx` (lines 68–76)
  - `Frontend/src/pages/interview/InterviewRoomPage.jsx` (line 781)
- **Relevant components:** `DashboardPage`, `ReportsPage`, `InterviewsPage`, `InterviewRoomContent`
- **Current implementation:**
  - `DashboardPage` reads `stats.totalInterviews`, `candidatesScreened`, `averageScore`, `recommendedCandidates` while backend returns snake_case (`total_interviews`, etc.). Also checks `c.status === 'completed'` in a table where `interview-candidates` returns session status (`pending`/`active`/`completed`).
  - `ReportsPage` reads `report.overallScore` and `report.scoreHistory` while backend returns `overall_score` and `score_history`.
  - `InterviewsPage` reads `int.candidates`, `int.avgScore`, `int.date` which are absent from `InterviewRead`.
  - `InterviewRoomPage` reads `resumeAnalysis?.personalizedQuestion` while `/api/candidates/me/resume` returns `personalized_question` (note: `ResumeUpload.jsx` normalizes it, so only cached/direct payloads differ).
- **Problem or limitation:** Even once backend `NameError`/500s are fixed, UI displays `0`, blank charts, missing columns, or undefined values.
- **Severity:** **High**
- **Recommended change:** Establish one API contract convention (snake_case JSON matching Pydantic schemas, or centralized Axios response mappers) and enrich `InterviewRead` (or a summary endpoint) with `candidate_count`, `avg_score`, and `created_at`.
- **Dependencies:** ARCH-01, ARCH-02, ARCH-03.
- **Test required:** Contract tests comparing FastAPI OpenAPI schema / response fixtures against frontend service consumers.

### ARCH-05: GET Request Side-Effect Auto-Seeds Fake Interviews
- **File path:** `backend/app/services/interview_service.py` (lines 48–92)
- **Relevant function:** `get_interview_by_id`
- **Current implementation:** If an unknown `interview_id` is requested, it silently inserts a fake `"Frontend Developer Screening Interview"` into the DB (falling back to `recruiter_id="default-recruiter"` if no users exist).
- **Problem or limitation:** Breaks REST idempotency, hides 404s, causes FK constraint failures on PostgreSQL, and allows arbitrary callers to pollute the `interviews` table with junk IDs.
- **Severity:** **High**
- **Recommended change:** Remove auto-seeding from `get_interview_by_id` so it cleanly returns `None` (HTTP 404). Move any demo seed logic into an explicit CLI script under `backend/scripts/`.
- **Dependencies:** Remove hardcoded mock interview IDs from `CandidateDashboardPage.jsx`.
- **Test required:** Test `GET /api/interviews/nonexistent-id` returns 404 and does not increase row count.

### ARCH-06: Dual Route Mounting & Config/CORS Override in `main.py`
- **File path:** `backend/main.py` (lines 72–89), `backend/app/core/config.py`
- **Relevant code:** `app.include_router(api_router, prefix="/api")` AND `app.include_router(api_router)`; hardcoded `allow_origin_regex` ignoring `settings.ALLOW_ORIGINS`.
- **Current implementation:** Every route is exposed twice (`/api/...` and `/...`), `settings.ALLOW_ORIGINS` is completely unused, and there are two duplicate `/health/ping` definitions.
- **Problem or limitation:** Confuses OpenAPI docs, weakens CORS control (allows every `*.vercel.app` domain globally with `allow_credentials=True`), and hides misconfigured frontend base URLs.
- **Severity:** **High**
- **Recommended change:** Mount API router strictly under `/api`, use `settings.ALLOW_ORIGINS` (plus optional env-configured regex for preview deploys), and remove the duplicate commented-out block and duplicate ping handler.
- **Dependencies:** Verify `Frontend/.env` `VITE_API_URL` ends with `/api`.
- **Test required:** Verify `/api/health/ping` returns 200, unprefixed routes return 404 (unless intentionally kept as health alias), and disallowed CORS origins are rejected.

### ARCH-07: Hardcoded Mock Data in Live Recruiter & Candidate Flows
- **File paths:**
  - `backend/app/api/routes/interviews.py` (lines 180–217: hardcoded `trends`, `/dashboard/activity`, `/dashboard/performance`)
  - `Frontend/src/pages/candidate/CandidateDashboardPage.jsx` (uses `candidateInterviews` from `mockData.js`)
  - `Frontend/src/pages/recruiter/DashboardPage.jsx` (line 30: `/reports/cand-sukesh`)
  - `Frontend/src/layouts/DashboardSidebar.jsx` (line 11: `/reports/cand-sukesh`; line 12 duplicates `/recruiter/dashboard`)
  - `Frontend/src/pages/recruiter/SettingsPage.jsx` (toast-only save, no backend persistence)
  - `Frontend/src/services/mockData.js` (landing FAQ claims "SOC 2 compliant" and "92% agreement")
- **Problem or limitation:** Users see fabricated metrics, broken links (`/reports/cand-sukesh`), and inaccurate compliance/accuracy claims.
- **Severity:** **High**
- **Recommended change:** Replace mock dashboard endpoints with SQL aggregations (returning empty arrays/zeroes when no data exists); wire `CandidateDashboardPage` to real backend APIs; remove hardcoded `cand-sukesh` links; scrub unverified compliance claims in `mockData.js`.
- **Dependencies:** ARCH-01, ATS-01 (application/interview assignment model).
- **Test required:** API tests verifying dashboard activity/performance reflect actual DB rows (and empty state when DB is empty).

### ARCH-08: Duplicated & Drifted `backend/livekit-agent/` Directory
- **File path:** `backend/livekit-agent/` (`pyproject.toml`, `uv.lock`, `.venv/`, `.env.local`, `chroma_store/`)
- **Current implementation:** Leftover directory with no Python source files, stale secrets file (`.env.local`), separate Chroma index, and conflicting dependency ranges vs. `backend/requirements.txt`.
- **Problem or limitation:** Developers risk installing/editing the wrong venv or env file; confusion over which Chroma index is authoritative; larger git clone.
- **Severity:** **Medium**
- **Recommended change:** Consolidate on `backend/` as the single Python project/env (or intentionally move agent code if a separate worker container is desired later), unify dependency pins into one lockfile, and archive/remove the orphaned directory after confirming no deployment references it.
- **Dependencies:** Team confirmation of deployment target (Render/Railway start commands).
- **Test required:** Verify `python -m app.agents.agent dev` runs cleanly using only `backend/.venv` and `backend/.env`.

### ARCH-09: Broken Frontend Error Handling, Unused React Query, and ESLint Failures
- **File paths:**
  - `Frontend/src/api/queryClient.js` (line 8: `cacheTime` instead of v5 `gcTime`)
  - `Frontend/src/layouts/ClerkRootLayout.jsx` (lines 1, 10–17: calls `setAuthTokenProvider` during render; unused `useEffect`)
  - `Frontend/src/layouts/CandidateLayout.jsx` (lines 18–26: uses `<a href>` causing full page reloads)
  - `Frontend/src/pages/recruiter/CreateInterviewPage.jsx` (line 59: `setStep(2)` skips Step 1 question review!)
  - `Frontend/src/pages/recruiter/DashboardPage.jsx`, `InterviewsPage.jsx`, `CandidatesPage.jsx`, `ReportsPage.jsx` (no `.catch()` / error state; don't use React Query)
  - `Frontend/src/components/practice/PracticeAnalytics.jsx`, `QuizFlashcards.jsx` (ESLint `react-hooks/immutability` errors calling `fetch*` before declaration; no error state)
  - `Frontend/src/pages/interview/InterviewRoomPage.jsx` (lines 579–770: 17 ESLint `no-unused-vars` errors; no Next/Finish buttons; duplicates audio via `track.attach()` + `<RoomAudioRenderer />`; `sessionStorage` `sessionId` not scoped by `interviewId`; timer hardcoded to `600s` instead of `interview.duration_minutes * 60`; completion modal removed)
  - `Frontend/src/components/avatar/AvatarProvider.jsx` (hardcodes `connected = true`, `muted = false`; `react-refresh/only-export-components` ESLint error)
- **Verified check:** `npx eslint . --max-warnings 9999` failed with **25 errors, 0 warnings** (exit code 1).
- **Severity:** **Medium** (High for `InterviewRoomPage` UX bugs: stuck on Q1, duplicate audio, stale `sessionId`).
- **Recommended change:** Move `setAuthTokenProvider` into `useEffect`; rename `cacheTime` → `gcTime`; migrate data fetching to `useQuery` with explicit error/empty states; fix `CreateInterviewPage` to go to Step 1; fix `<Link>` in `CandidateLayout`; clean up `InterviewRoomPage` audio attach, scoped `sessionId`, dynamic duration timer, and completion/exit flow; fix all 25 ESLint errors and add `npm run lint` to CI.
- **Dependencies:** ARCH-04.
- **Test required:** `npm run lint` passes with 0 errors; Vitest/RTL smoke tests for `ProtectedRoute`, `CreateInterviewPage`, `ReportsPage`, and `InterviewRoomPage`.

### ARCH-10: Unmanaged Schema Migrations & `create_all` Startup Pattern
- **File paths:** `backend/main.py` (line 53), `backend/migrations/0001_initial.sql`, `backend/app/models/*.py`
- **Current implementation:** `main.py` calls `Base.metadata.create_all` on every startup. `0001_initial.sql` is PostgreSQL-only DDL that omits `practice_sessions` and `practice_logs`. `alembic` is not installed.
- **Problem or limitation:** Cannot safely evolve schemas in production (PostgreSQL or SQLite), cannot add columns/indexes for ATS entities, and SQL/ORM drift already exists (`ON DELETE CASCADE` in SQL vs. missing in SQLAlchemy `ForeignKey`).
- **Severity:** **High**
- **Recommended change:** Adopt Alembic with async support, generate baseline migration matching all 10 existing tables + FK indexes, and replace `create_all` in production with `alembic upgrade head`.
- **Dependencies:** None (must precede ATS schema additions).
- **Test required:** Migration test running `alembic upgrade head` on a fresh SQLite DB and verifying schema parity with models.

### ARCH-11: Dependency & Environment Hygiene Drift
- **File paths:** `backend/requirements.txt`, `backend/app/core/config.py`, `backend/app/services/auth_service.py`
- **Current implementation:**
  - `uvicorn==0.23.2` installed vs. `>=0.30.1` required.
  - `asyncpg==0.27.0` installed vs. `>=0.29.0` required.
  - `psycopg2-binary` listed but not installed.
  - `email-validator` used by `EmailStr` in `schemas/user.py` but not listed in `requirements.txt`.
  - AI provider env vars (`GOOGLE_API_KEY`, `GEMINI_MODEL`, `DEEPGRAM_API_KEY`, `CARTESIA_*`, `OPENAI_API_KEY`, `COMPANY_PDF_PATH`, `CHROMA_DIR`) are NOT declared in `app/core/config.py` `Settings`; services read `os.getenv` / `os.environ.get` inconsistently.
  - Deprecated APIs: `UserRead.from_orm(user)` (Pydantic v1), `datetime.utcnow()` (Python 3.12+ deprecated) in `interview.py` and `resume_service.py`.
- **Severity:** **Medium**
- **Recommended change:** Centralize all env vars in `Settings` (with optional defaults for non-required providers), pin dependencies cleanly (plus dev dependencies file with `pytest`, `ruff`, `alembic`, `httpx`), upgrade mismatched installed packages, and replace `from_orm` / `datetime.utcnow()`.
- **Dependencies:** None.
- **Test required:** Clean venv install test + app settings import test.

### ARCH-12: README Documentation Significantly Out of Sync with Code
- **File path:** `README.md`
- **Current implementation:** Contains two concatenated README documents (line 262 restarts with badges including `status-production-ready`, conflicting env var `NEXT_PUBLIC_LIVEKIT_URL` vs. none, claims Cartesia `sonic-3` TTS is active when Deepgram Aura is actually selected first, lists empty dirs `repositories/` as active, describes Dockerfiles that do not exist).
- **Severity:** **Low**
- **Recommended change:** Deduplicate `README.md` into a single accurate guide reflecting actual setup, TTS/STT defaults, and honest pre-production status.
- **Dependencies:** Completion of Phase 0 fixes and env consolidation.
- **Test required:** Manual walkthrough of clean local setup following README instructions.

---

## 6. Assumptions & Items Requiring Live Verification
- **Live external API keys / model names:** Not probed during read-only audit (no network calls). Exact behavior of `GEMINI_MODEL` / `gemini-3.6-flash` and `models/embedding-001` requires live API verification.
- **Deployment platform config:** Render/Railway/Vercel dashboard settings are outside the repository and were not inspected.
- **Unused assets:** `Frontend/src/assets/react.svg`, `vite.svg`, `hero.png` appear to be unused template assets; confirm with reference scan before removal.
