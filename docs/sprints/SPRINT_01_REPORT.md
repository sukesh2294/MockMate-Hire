# MockMate Hire 2.0 — Sprint 1 Completion Report (Foundation & Stabilization)

**Sprint:** Sprint 1 — Foundation & Stabilization  
**Date:** 2026-12-20  
**Constraints respected:** Existing `backend/MockMate.db` preserved untouched; zero tables dropped or recreated; no Git history rewritten; no local resumes/user data deleted; pre-existing unstaged changes in `backend/app/agents/graph.py` preserved identically (`26 insertions(+), 39 deletions(-)`); no microservices added; no secret values logged or committed.

---

## 1. Files Changed

### Created
- `backend/app/ai/__init__.py`
- `backend/app/ai/providers.py` — Explicit STT/LLM/TTS provider resolution and LiveKit plugin builders reading solely from `Settings`.
- `backend/requirements-dev.txt` — Dev/test/lint/migration dependencies (`pytest`, `pytest-asyncio`, `ruff`, `alembic`).
- `backend/pyproject.toml` — Pytest (`-m 'not live'`) and Ruff config (per-file ignores preserving `app/agents/graph.py` untouched).
- `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako` — Async Alembic setup bound to `settings.DATABASE_URL`.
- `backend/alembic/versions/0001_baseline_existing_tables.py` — Non-destructive baseline creating only missing tables (no-op downgrade).
- `backend/.env.example`, `Frontend/.env.example` — Sanitized environment templates (placeholders only).
- `backend/tests/conftest.py` — Isolated in-memory SQLite fixtures (never touches `backend/MockMate.db`).
- `backend/tests/test_config.py`, `test_providers.py`, `test_auth.py`, `test_interviews_and_ownership.py`, `test_candidates_and_reports.py`, `test_livekit.py`, `test_resume_upload.py`, `test_live_providers.py`.
- `docs/sprints/SPRINT_01_REPORT.md` (this file).

### Modified (Functional & Config)
- `backend/app/core/config.py` — Single validated `Settings` model covering core, Clerk, CORS, LiveKit, storage/upload limits, and explicit AI provider configuration + `validate_startup_config()` + `safe_summary()`.
- `backend/main.py` — Startup validation & safe summary log; strict `settings.ALLOW_ORIGINS` CORS (removed wildcard `*.vercel.app` regex); removed duplicate root router mount (kept `/api` canonical plus `/health/ping` & `/api/health/ping`).
- `backend/app/api/routes/health.py` — Fixed legacy `"Virento Hire"` branding to `"MockMate Hire"`.
- `backend/app/api/routes/auth.py` — Added `POST /api/auth/provision-recruiter` gated by `X-Provisioning-Secret`.
- `backend/app/api/routes/candidates.py` — Switched to `require_recruiter` and scoped `list_candidates` to `recruiter_id=current_user.id`.
- `backend/app/api/routes/reports.py` — Scoped recruiter report lookups to `recruiter_id=current_user.id`.
- `backend/app/api/routes/interviews.py` — Added missing `func` & `User` imports; required auth & ownership on `GET /{interview_id}` and `POST /{interview_id}/analysis`; enforced `require_candidate` and `409 Conflict` on closed interviews in `POST /{interview_id}/sessions` (removed status mutation); added `max_length=10000` on `answer_text`; replaced fabricated dashboard `trends` with `0`.
- `backend/app/api/routes/livekit.py` — Added DB session ownership checks for both `practice` and `interview` modes; server-derived `identity` and `room_name`; enforced TTL and structured metadata.
- `backend/app/schemas/report.py` — Added `ScoreHistoryItem(question: str, score: int)` fixing Pydantic `ValidationError`.
- `backend/app/schemas/user.py` — Added `RecruiterProvisionRequest`.
- `backend/app/schemas/practice.py` — Added length bounds (`max_length`) on `session_id`, `question_text`, and `candidate_answer`.
- `backend/app/services/auth_service.py` — Removed trust of `unsafe_metadata`, `metadata`, and top-level `role`; blocked existing-user self-promotion; added JWKS TTL + forced refresh on unknown `kid`; optional `CLERK_AUDIENCE` enforcement; HTTP 503 on JWKS failure; migrated `from_orm` → `model_validate`; added `provision_recruiter_role()` with `hmac.compare_digest`.
- `backend/app/services/candidate_service.py` — Added missing `Interview` & `InterviewSession` imports; enforced recruiter ownership scoping; replaced N+1 query with single join query; ordered reports by `created_at.desc()`.
- `backend/app/services/interview_service.py` — Removed fake interview auto-seeding side effect from `get_interview_by_id()`.
- `backend/app/services/livekit_service.py` — Applied `.with_ttl(timedelta(minutes=effective_ttl))`, optional `metadata`, and explicit `allow_room_create`.
- `backend/app/services/resume_service.py` — Added extension, MIME, size (`413`), empty-file, and `%PDF-` magic-byte checks; server-controlled UUID filename; resolved path traversal guard; async `to_thread` PDF parsing and file write; timezone-aware UTC timestamp.
- `backend/app/services/practice_service.py` — Replaced direct `os.environ.get` reads with `settings` (no AI behavior redesign).
- `backend/app/agents/agent.py` — Switched STT/TTS plugin creation to explicit `build_livekit_stt(settings)` / `build_livekit_tts(settings)` with safe logging and UUID-safe `session_id` extraction.
- `backend/requirements.txt` — Declared `email-validator>=2.0.0` (already transitively installed); no existing packages upgraded.
- `.gitignore` — Added rules for `*.db*`, `*.sqlite*`, `backend/storage/`, `**/chroma_store/`, `backend/KMS/logs/`, `backend/scratch/`, `.env.*` (except `!.env.example`), and tool caches.
- `.github/workflows/ci.yml` — Added frontend `npm run lint` + `npm run build` and backend `compileall` + `ruff check` + `pytest` (offline).

### Style-Only (Ruff Auto-Fix, Zero Behavior Change)
- `backend/app/models/*.py`, `backend/app/schemas/{candidate,interview,resume}.py`, `backend/app/api/routes/practice.py`, `backend/app/services/evaluation_service.py` (import sorting & unused import removal).

### Deliberately Untouched
- `backend/app/agents/graph.py` — Pre-existing unstaged diff preserved verbatim (`git diff --stat`: `1 file changed, 26 insertions(+), 39 deletions(-)`).
- `backend/MockMate.db` — Zero changes (`git diff --stat backend/MockMate.db` empty).
- `backend/storage/resumes/*` — All 23 local files retained intact.

---

## 2. Defects Fixed

| Defect | Fix | Contract Impact |
| --- | --- | --- |
| Missing `func` and `User` imports in `interviews.py` | Imported `func` from `sqlalchemy` and `User` from `app.models.user` | Restores 5 dashboard endpoints from runtime `NameError` to HTTP 200 |
| Missing `InterviewSession` and `Interview` imports in `candidate_service.py` | Imported both models | Restores `GET /api/candidates/` and `GET /api/reports/{candidate_id}` from `NameError` to HTTP 200 |
| `ReportRead.score_history: List[Dict[str, int]]` rejected `"Q1"` strings | Typed as `List[ScoreHistoryItem]` (`question: str, score: int`) | Preserves exact intended JSON contract `[{"question": "Q1", "score": 80}]` |
| `get_interview_by_id()` auto-seeded fake rows on unknown IDs | Returns `None` → HTTP `404` | Intentional fix: unknown IDs now return `404` instead of polluting DB |
| `create_livekit_token()` ignored `ttl_minutes` | Applies `.with_ttl(timedelta(minutes=effective_ttl))` | Tokens now expire after `LIVEKIT_TOKEN_TTL_MINUTES` (default 30) |
| `agent.py` silently used Deepgram TTS and ignored Cartesia env vars | Explicit `TTS_PROVIDER=cartesia` default via `app.ai.providers` | Matches documented stack; Deepgram Aura is explicit fallback only |
| `agent.py` room parsing failed for UUID-UUID rooms | Added 36-char UUID prefix extraction fallback alongside `-int-` and `practice-` | Backward-compatible with existing `int-*` and `practice-*` rooms |

---

## 3. Security Improvements

1. **Clerk privilege escalation closed:** `unsafe_metadata`, `metadata`, and top-level `role` claims are ignored; only server-controlled `public_metadata.role` within `{"candidate", "recruiter"}` is honored on initial creation; existing users cannot self-promote via JWT claims.
2. **Server-side recruiter provisioning workflow:** Added `POST /api/auth/provision-recruiter` gated by `X-Provisioning-Secret` (`hmac.compare_digest` against `RECRUITER_PROVISIONING_SECRET`); disabled (HTTP `503`) when unset.
3. **JWKS hardening:** Added TTL caching (`CLERK_JWKS_TTL_SECONDS`, default 3600s), single forced refresh on unknown `kid`, optional `CLERK_AUDIENCE` verification, and HTTP `503` on provider failure.
4. **Interview access control:** `GET /api/interviews/{id}` and `POST /api/interviews/{id}/analysis` enforce authentication and ownership/status checks; `POST /api/interviews/{id}/sessions` requires `candidate` role and rejects non-active interviews with `409` without mutating status.
5. **LiveKit token authorization & anti-spoofing:** Tokens are issued only after DB ownership verification (`PracticeSession` or `InterviewSession`); `room_name` and `identity` (`{role}-{user_id}`) are derived server-side so clients cannot impersonate `ai-agent`/`interviewer` or join others' rooms.
6. **Resume upload hardening:** Validates extension (`.pdf`), MIME (`application/pdf`/`application/x-pdf`), non-empty body, max size (`5 MB` default, HTTP `413`), and `%PDF-` magic bytes; writes under server-generated UUID filename inside resolved `RESUME_STORAGE_DIR` (blocks path traversal); parses PDF via `asyncio.to_thread`.
7. **Recruiter ownership isolation:** `GET /api/candidates/` and `GET /api/reports/{candidate_id}` now scope results to interviews owned by the authenticated recruiter (`Interview.recruiter_id == current_user.id`).
8. **CORS tightening:** Removed hardcoded global `*.vercel.app` regex; uses `settings.ALLOW_ORIGINS` (plus opt-in `settings.ALLOW_ORIGIN_REGEX`).
9. **Input bounds:** Added `max_length=10000` on interview analysis & practice answer text payloads.
10. **Startup secret safety:** `settings.safe_summary()` logs only provider/model names and boolean key-presence flags.

---

## 4. Dependencies Added or Changed

### `backend/requirements.txt`
- Added `email-validator>=2.0.0` (already transitively installed at `2.3.0`; explicitly required by `EmailStr` in `app/schemas/user.py`).
- No existing packages were upgraded.

### `backend/requirements-dev.txt` (installed in `backend/.venv`)
- `pytest==8.4.2` (`>=8.0.0,<9.0.0`)
- `pytest-asyncio==0.26.0` (`>=0.24.0,<1.0.0`)
- `ruff==0.17.8` (`>=0.6.0,<1.0.0`)
- `alembic==1.20.1` (`>=1.13.0,<2.0.0`)

### Verified SDK Versions & Supported Models (`backend/.venv`)
- `livekit-agents==1.8.0`, `livekit-plugins-cartesia==1.8.0`, `livekit-plugins-deepgram==1.8.0`
- Cartesia `TTSModels`: `sonic`, `sonic-2`, `sonic-lite`, `sonic-preview`, `sonic-turbo`, `sonic-3` (default `sonic-3`, voice `f786b574-daa5-4673-aa0c-cbe3e8534c02`).
- Deepgram `STTModels`: includes `nova-3`; Deepgram `TTSModels`: includes `aura-helios-en`, `aura-2-helios-en`, `aura-2-andromeda-en`.
- `AccessToken.with_ttl` and `AccessToken.with_metadata`: confirmed present.

### Duplicated / Conflicting Dependencies Noted (Not Modified Yet)
- `backend/livekit-agent/pyproject.toml` still holds divergent ranges (`livekit-agents~=1.5`, `langchain>=1.3.4`, `pypdf>=6.13.1`) vs. `backend/requirements.txt` (`livekit-agents>=1.8.0`, `langchain>=0.3.0`, `pypdf==4.3.1`).
- Installed runtime drift remains documented in Phase 0 (`uvicorn==0.23.2` vs `>=0.30.1`, `asyncpg==0.27.0` vs `>=0.29.0`, `psycopg2-binary` not installed). Not upgraded in Sprint 1 without compatibility testing.

---

## 5. Tests Added & Exact Results

| Command | Result |
| --- | --- |
| `backend\.venv\Scripts\python.exe -m pytest -v` | **`24 passed, 1 deselected in 1.25s`** (exit `0`). The 1 deselected test is `tests/test_live_providers.py::test_live_provider_config_presence_only` (`@pytest.mark.live`). |
| `backend\.venv\Scripts\ruff.exe check main.py app tests` | **`All checks passed!`** (exit `0`). |
| `backend\.venv\Scripts\python.exe -m compileall -q main.py app` | Exit `0`. |
| Alembic `upgrade head` on isolated temp SQLite DB | Exit `0`; created `alembic_version` + all 10 application tables. |

**Coverage by test file (all offline, isolated in-memory SQLite):**
- `test_config.py` (4 passed) — blank required field rejection, JSON/CSV origin parsing, `safe_summary()` redaction, `GEMINI_API_KEY` alias.
- `test_providers.py` (6 passed) — explicit Cartesia selection even when Deepgram key present, explicit Deepgram fallback, error when fallback disabled, required STT/LLM key errors, explicit Gemini selection.
- `test_auth.py` (5 passed) — `unsafe_metadata`/`metadata`/top-level `role` ignored, `public_metadata` accepted, self-promotion blocked, JWKS 503 error handling, recruiter provisioning workflow (503/403/200).
- `test_interviews_and_ownership.py` (3 passed) — unauth 401, unknown ID 404 without auto-seeding, recruiter/candidate ownership & closed-session 409 without status mutation, all 5 dashboard endpoints return 200.
- `test_candidates_and_reports.py` (2 passed) — `ReportRead` string `question` label serialization, recruiter/candidate isolation across `list_candidates`, `get_candidate_report`, `/api/candidates/`, and `/api/reports/{id}`.
- `test_livekit.py` (1 passed) — unauth 401, cross-user 403 for practice & interview rooms, server-assigned identity (blocks `"ai-agent"` spoof), room name, and TTL (`exp - nbf == ttl * 60`).
- `test_resume_upload.py` (3 passed) — bad extension/MIME/magic-bytes/empty/oversized (`413`) rejection, traversal blocked, UUID server-controlled filename using real `PdfWriter`-generated PDF.
- `test_live_providers.py` (1 deselected, optional `-m live`) — checks active provider resolution only, prints no secrets.

*Live external API smoke tests (real Gemini / Deepgram / Cartesia / Clerk / LiveKit network calls) were NOT executed in Sprint 1.*

---

## 6. Remaining Issues (For Next Sprints)

1. **Frontend ESLint failures:** `.github/workflows/ci.yml` now runs `npm run lint`, which currently fails with **25 pre-existing errors** identified in Phase 0 (`InterviewRoomPage.jsx`, `PracticeAnalytics.jsx`, `QuizFlashcards.jsx`, `AvatarProvider.jsx`, `ClerkRootLayout.jsx`, `CreateInterviewPage.jsx`, `MockInterviewRoom.jsx`).
2. **Frontend/backend contract mismatches:** `DashboardPage.jsx`, `ReportsPage.jsx`, and `InterviewsPage.jsx` still expect camelCase/missing fields; `CandidateDashboardPage.jsx` still uses `mockData.js`.
3. **Frontend auth flow:** `/candidate/:id` and `/interview/:id` routes are not yet wrapped in `ProtectedRoute`, and `ProtectedRoute.jsx` fails open if `/me` errors.
4. **Live AI intelligence (deferred per Sprint 1 scope):** `practice_service.py` still falls back to heuristics when `LLM_PROVIDER=gemini` (Gemini structured-output client comes in Sprint 2); `agent.py`/`graph.py` still lack transcript lifecycle hooks, resume/JD grounding, adaptive follow-ups, and automated report generation.
5. **Multi-tenant ATS schema:** No `organizations`, `jobs`, `applications`, `pipeline_stages`, or `answer_evaluations` tables yet.
6. **Hardcoded dashboard charts:** `/dashboard/activity` and `/dashboard/performance` still return static sample arrays.
7. **Orphaned directory:** `backend/livekit-agent/` remains until deployment references are confirmed.
8. **Sensitive Git-tracked files (37 paths):** Untracking commands prepared below; not executed automatically.

---

## 7. Database Migration Status

- **`backend/MockMate.db`:** Untouched and preserved with all existing rows.
- **Alembic status:** Configured with async engine and baseline revision `0001_baseline` (`backend/alembic/versions/0001_baseline_existing_tables.py`).
- **Verified:** `alembic upgrade head` succeeded on a fresh temporary SQLite DB, creating all 10 tables plus `alembic_version`.
- **To adopt Alembic on your existing local `MockMate.db` (run manually when ready, after backing up):**
  ```powershell
  Copy-Item backend\MockMate.db backend\MockMate.db.bak
  Set-Location backend
  .\.venv\Scripts\alembic.exe stamp 0001_baseline
  ```

---

## 8. Sensitive Repository Data — Untrack Commands & Rotation Assessment

**Verified tracked paths (37 total):**
- `backend/MockMate.db` (1 file)
- `backend/storage/resumes/*.pdf` (23 files)
- `backend/app/rag/chroma_store/*` (5 files)
- `backend/livekit-agent/chroma_store/*` (5 files)
- `backend/scratch/*.py` (3 files)

**Commands to untrack while keeping ALL local files intact (do NOT run until ready to commit cleanup):**
```powershell
git rm --cached backend/MockMate.db
git rm --cached -r backend/storage/resumes
git rm --cached -r backend/app/rag/chroma_store
git rm --cached -r backend/livekit-agent/chroma_store
git rm --cached -r backend/scratch
git status
```

**Credential rotation / history cleanup assessment:**
- `.env` and `.env.local` files are **NOT** currently tracked in Git (`git ls-files` clean). *Note:* historical commits were not scanned with a secret scanner (`gitleaks`/`trufflehog` recommended before any public release), so rotate keys only if they were ever committed in prior commits or shared externally.
- **Git history cleanup IS recommended** for the 23 tracked PDFs in `backend/storage/resumes/` (which include personal-looking documents such as `S_Resume.pdf.pdf`, `bonafidemith.pdf`, and `Annapurna_Yojana_Family_Level_Data_Collection_Form.pdf`) and `backend/MockMate.db` if this repository is or was ever pushed to a shared/public remote. Perform manually using `git filter-repo` after team coordination.

---

## 9. Manual Verification Steps & Rollback

### Manual Verification Steps
1. **Backend startup:** From `backend/`, run `uvicorn main:app --reload --port 8000` and confirm startup logs show `safe_summary()` with **no secret values**, `tts_provider: 'cartesia'`, `stt_provider: 'deepgram'`, `llm_provider: 'gemini'`.
2. **Health check:** `GET http://localhost:8000/api/health/ping` → `{"status":"ok","message":"pong"}`.
3. **Recruiter provisioning (when needed):** Set `RECRUITER_PROVISIONING_SECRET` in `backend/.env`, then call `POST /api/auth/provision-recruiter` with header `X-Provisioning-Secret` and JSON `{"user_id": "<db-user-id>"}`.
4. **Live provider smoke test (optional, uses real keys):** From `backend/`, run `.\.venv\Scripts\python.exe -m pytest -m live` and test one short voice call in LiveKit verifying Cartesia audio frames (check agent logs for Cartesia WebSocket connection).
5. **Resume upload:** Upload a valid PDF (<5 MB) as a candidate and verify a UUID-named `.pdf` is created in `backend/storage/resumes/`. Upload a `.txt` renamed to `.pdf` and verify HTTP `400`.
6. **Frontend CI caveat:** Resolve the 25 pre-existing ESLint errors before expecting the new CI frontend lint job to turn green.

### Risks & Rollback Instructions
- **Risk:** Clients previously relying on unauthenticated `GET /api/interviews/{id}`, spoofed LiveKit `identity`/`room_name`, or `unsafe_metadata` recruiter signup will now receive `401`/`403`/`404`. Recruiter onboarding must use Clerk `public_metadata.role` (admin-set) or `POST /api/auth/provision-recruiter`.
- **Risk:** If `CARTESIA_API_KEY` is invalid at runtime, `agent.py` now explicitly attempts Cartesia (matching `TTS_PROVIDER=cartesia`) instead of silently using Deepgram Aura. To temporarily revert TTS to Deepgram Aura without code changes, set `TTS_PROVIDER=deepgram` in `backend/.env`.
- **Risk:** Hardcoded CORS `*.vercel.app` regex was removed; add your exact production frontend origin to `ALLOW_ORIGINS` (or a narrowly scoped `ALLOW_ORIGIN_REGEX`) in deployment settings.
- **Rollback:** All changes are isolated in Git working tree (no destructive DB mutations occurred). Revert individual files via `git checkout -- <path>` (avoiding `backend/app/agents/graph.py` if you want to keep your prior edits) and remove newly created untracked files if rolling back the entire sprint.
