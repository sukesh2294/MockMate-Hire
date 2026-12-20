# MockMate Hire 2.0 — Security & Reliability Audit (Phase 0)

**Audit date:** 2026-12-20  
**Mode:** Read-only repository audit  
**Secret hygiene:** No API keys, tokens, credentials, or `.env` values are included in this document. Only variable *names* and `<SET>`/`<EMPTY>` status were inspected.

---

## 1. Executive Summary

The repository currently has **multiple Critical and High security vulnerabilities** that must be remediated **before any external/pilot deployment** and **before adding multi-tenant ATS data**. The most urgent issues are:

1. **Privilege escalation to recruiter** via client-writable Clerk `unsafe_metadata`.
2. **Unauthenticated & unauthorized API endpoints** (`GET /api/interviews/{id}`, `POST /api/livekit/token`, global recruiter access to all candidates/reports).
3. **Path traversal & unrestricted file upload** in `resume_service.py`.
4. **Personal data & local database committed to Git** (`backend/MockMate.db` + 23 uploaded PDFs under `backend/storage/resumes/` including personal resumes/forms).
5. **Missing automated tests, missing CI quality gates, and silent UI/API failures.**

---

## 2. Security & Reliability Findings

### SEC-01: Privilege Escalation via Client-Writable Clerk `unsafe_metadata`
- **File path:** `backend/app/services/auth_service.py` (lines 84–88, 108–113)
- **Relevant function:** `get_or_create_user`
- **Current implementation:**
  ```python
  meta = payload.get("public_metadata") or payload.get("unsafe_metadata") or payload.get("metadata") or {}
  if isinstance(meta, dict) and meta.get("role"):
      role = meta.get("role")
  elif payload.get("role"):
      role = payload.get("role")
  ```
  And for existing users: `if role != "candidate" and user.role != role: user.role = role`.
- **Problem or limitation:** In Clerk, `unsafe_metadata` is **writable directly from the client browser SDK**. Any candidate can set `unsafe_metadata.role = "recruiter"`, obtain a valid Clerk JWT, and automatically promote themselves to recruiter on any API request! Also `role` is not validated against an allowlist (`{"candidate", "recruiter"}`) before writing to the DB, causing potential Pydantic `Literal` errors.
- **Severity:** **Critical**
- **Recommended change:** **Never trust `unsafe_metadata` for authorization or roles.** Read roles strictly from backend DB / `public_metadata` (admin-only in Clerk) / organization memberships, validate against an explicit allowlist, and remove automatic self-promotion on existing users. Add a proper server-controlled recruiter onboarding flow (e.g., org creation or invite acceptance).
- **Dependencies:** Also update `Frontend/src/pages/auth/SignupPage.jsx` / `authRole.js` so recruiter signup routes through a controlled server endpoint instead of assuming client role selection grants access.
- **Test required:** Auth unit test asserting a JWT containing `unsafe_metadata={"role": "recruiter"}` creates/keeps `role="candidate"`.

### SEC-02: Missing JWT Audience Verification & Unbounded JWKS Cache
- **File path:** `backend/app/services/auth_service.py` (lines 14–56)
- **Relevant functions:** `fetch_clerk_jwk_set`, `verify_clerk_token`
- **Current implementation:**
  - `options={"verify_aud": False}` disables audience validation.
  - `_jwks_cache` is cached globally forever with no TTL and no retry/refresh when an unknown `kid` arrives.
  - `httpx` network/HTTP exceptions are uncaught (surface as HTTP 500 instead of 503).
  - Also uses `UserRead.from_orm(user)` (deprecated in Pydantic v2).
- **Problem or limitation:** Tokens issued for a different audience sharing the same issuer could be accepted; Clerk signing key rotation breaks authentication permanently until process restart.
- **Severity:** **High**
- **Recommended change:** Add TTL-based JWKS caching (e.g., 1 hour) + one forced refresh on unknown `kid`; validate `aud`/`azp` against configured `CLERK_AUDIENCE` / `ALLOW_ORIGINS`; validate `exp`/`nbf`; catch `httpx.HTTPError` and return HTTP 503; migrate to `UserRead.model_validate(user)`.
- **Dependencies:** `ARCH-11` (`Settings`).
- **Test required:** Unit tests for expired token (401), wrong issuer (401), unknown `kid` triggering single JWKS refresh, and JWKS outage (503).

### SEC-03: Missing Authentication & Role Authorization on Interview Endpoints
- **File paths:** `backend/app/api/routes/interviews.py` (lines 55–68, 76–98, 326–348), `Frontend/src/routes/index.jsx` (lines 57–64), `Frontend/src/routes/ProtectedRoute.jsx` (line 17)
- **Relevant functions/components:** `get_interview`, `analyze_interview_answer`, `create_interview_session`, `ProtectedRoute`, router
- **Current implementation:**
  - `GET /api/interviews/{interview_id}` has **NO `get_current_user` dependency** (completely unauthenticated, AND triggers auto-seeding!).
  - `POST /api/interviews/{interview_id}/sessions` allows any role (not `require_candidate`) and **silently mutates `interview.status = "active"`** even if closed/draft!
  - `POST /api/interviews/{interview_id}/analysis` does not verify candidate owns a session for that interview.
  - Frontend routes `/candidate/:id` and `/interview/:id` are **not wrapped in `ProtectedRoute`**.
  - `ProtectedRoute.jsx` line 17: `if (allowedRoles.length && currentUser && !allowedRoles.includes(currentUser.role))` **fails OPEN** when `useCurrentUser()` errors or returns `undefined`!
- **Severity:** **Critical**
- **Recommended change:** Require authentication on all interview endpoints (except explicit public invite-metadata preview if needed); enforce `require_candidate` + active status + invitation/ownership check on session creation; stop mutating `interview.status` in session creation; wrap `/candidate/:id` and `/interview/:id` in `ProtectedRoute`; make `ProtectedRoute` fail CLOSED on `isError` or missing `currentUser`.
- **Dependencies:** `ATS-06` (invitation tokens for unauthenticated/invited preview flow if desired).
- **Test required:** API authz matrix tests (unauth → 401, wrong role → 403, closed interview → 409/400); RTL test asserting `ProtectedRoute` blocks render when `/me` fails.

### SEC-04: Broken LiveKit Token Authorization & Identity Spoofing
- **File paths:** `backend/app/api/routes/livekit.py` (lines 10–24), `backend/app/services/livekit_service.py` (lines 5–26)
- **Relevant functions:** `create_livekit_session`, `create_livekit_token`
- **Current implementation:**
  - Does **not** verify `current_user` owns or is assigned to `interview_id`, `practice_session_id`, or `room_name`.
  - Accepts arbitrary client-supplied `identity` (user can impersonate `"ai-agent"` or `"interviewer"`, tricking frontend `activeSpeakersChanged` / `AvatarContainer`!).
  - `ttl_minutes: int = 30` parameter is **ignored** (never passed `.with_ttl(timedelta(minutes=ttl_minutes))` to `AccessToken`!).
  - Grants `room_create=True` unconditionally to every caller.
- **Severity:** **Critical**
- **Recommended change:** Look up the DB `InterviewSession` or `PracticeSession`, verify `session.candidate_id == current_user.id` (or recruiter owns interview's org), derive `room_name` strictly server-side (ignore client-supplied `room_name`), derive `identity` from `current_user.id` (and display name from DB, prefixed so clients cannot spoof `agent`/`interviewer`), enforce `ttl_minutes` via `.with_ttl(...)`, and tighten `VideoGrants` (`room_create` only for authorized session start).
- **Dependencies:** `AI-01` (room naming/metadata standard).
- **Test required:** API tests asserting User B gets 403/404 requesting token for User A's practice/interview session; token JWT decode test verifying `exp - iat == ttl` and server-assigned `identity`.

### SEC-05: Missing Cross-Tenant Ownership Checks on Candidates & Reports
- **File paths:** `backend/app/api/routes/candidates.py` (lines 17–24), `backend/app/api/routes/reports.py` (lines 12–23)
- **Relevant functions:** `read_candidates`, `read_candidate_report`
- **Current implementation:** Any user with `role == "recruiter"` can list **every candidate** in the database (`list_candidates`) and read **every candidate's report** (`read_candidate_report`), regardless of whether that candidate interviewed with them.
- **Severity:** **Critical**
- **Recommended change:** Scope `list_candidates` and `read_candidate_report` to `recruiter_id == current_user.id` immediately (and to `organization_id` membership once `organizations` is added in `ATS-01`).
- **Dependencies:** `ARCH-02`, `ATS-01`.
- **Test required:** Two-recruiter isolation test verifying Recruiter B cannot list Recruiter A's candidates or fetch their reports (403/404).

### SEC-06: Path Traversal & Unrestricted File Upload in Resume Storage
- **File path:** `backend/app/services/resume_service.py` (lines 68–95)
- **Relevant functions:** `analyze_resume`, `extract_text_from_pdf`, `extract_text_from_upload`
- **Current implementation:**
  - `file_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{file.filename}"` — **unsanitized `file.filename`** joined directly to `RESUME_STORAGE_DIR` (path traversal via `../` or Windows `\`!).
  - No max file size limit (DoS via huge upload read entirely into RAM).
  - Trusts client-supplied `file.content_type` header; non-PDF uploads are accepted and decoded as UTF-8.
  - Synchronous `PdfReader` and file write block the async event loop.
- **Severity:** **Critical**
- **Recommended change:** Ignore client filename for disk paths (store as `{uuid4}.pdf` inside resolved storage root and verify `dest.resolve().is_relative_to(base.resolve())`); enforce max size (e.g., 5 MB) while streaming; validate `.pdf` extension + `%PDF-` magic bytes; run `pypdf` parsing in `asyncio.to_thread` with page/time limits; plan migration to private object storage (S3/R2/GCS) for production.
- **Dependencies:** None.
- **Test required:** Upload tests verifying `../../evil.pdf` stays safely renamed/rejected, oversized file returns 413, non-PDF renamed to `.pdf` returns 400, and valid PDF succeeds.

### SEC-07: Sensitive User Uploads, SQLite DB, & Chroma Stores Committed to Git
- **File paths:** `.gitignore`, `backend/MockMate.db`, `backend/storage/resumes/*` (23 PDFs), `backend/app/rag/chroma_store/*`, `backend/livekit-agent/chroma_store/*`
- **Current implementation:** Verified via `git ls-files`: `MockMate.db` (contains user rows & parsed resume text), **23 uploaded PDF files** (including personal-looking files such as `S_Resume.pdf.pdf`, `bonafidemith.pdf`, `Annapurna_Yojana_Family_Level_Data_Collection_Form.pdf`), and both Chroma binary stores are tracked in Git. `.gitignore` only excludes `*.env`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`.
- **Severity:** **Critical** (privacy / PII exposure in repository)
- **Recommended change:** (With explicit approval, outside read-only Phase 0) Update `.gitignore` to ignore `*.db`, `*.sqlite*`, `storage/`, `chroma_store/`, `*.log`, `scratch/`; remove sensitive files from git tracking (`git rm --cached`) and consider history scrubbing (`git filter-repo`) + deleting/rotating any exposed personal files.
- **Dependencies:** Team sign-off before altering git history.
- **Test required:** Verify `git ls-files` no longer matches `*.db`, `storage/resumes/`, or `chroma_store/`.

### SEC-08: Overly Permissive CORS Regex Ignoring Config
- **File path:** `backend/main.py` (lines 72–79)
- **Current implementation:**
  ```python
  app.add_middleware(
      CORSMiddleware,
      allow_origin_regex=r"^https:\/\/.*\.vercel\.app$|^http:\/\/localhost:\d+$",
      allow_credentials=True,
      allow_methods=["*"],
      allow_headers=["*"],
  )
  ```
- **Problem or limitation:** Allows **any** `*.vercel.app` site hosted by anyone on the internet to make credentialed cross-origin requests to the backend, ignoring `settings.ALLOW_ORIGINS`.
- **Severity:** **High**
- **Recommended change:** Use explicit `allow_origins=settings.ALLOW_ORIGINS`, restrict preview regex to your specific project prefix only (if needed) via an env var, and avoid wildcard `*.vercel.app` with `allow_credentials=True`.
- **Dependencies:** `ARCH-06`.
- **Test required:** CORS preflight test confirming configured origin is allowed and arbitrary `https://evil.vercel.app` is rejected.

### SEC-09: Secrets Hygiene Check (Env File Key Inventory — No Values Exposed)
- **Files checked:** `backend/.env`, `backend/livekit-agent/.env.local`, `Frontend/.env`
- **Verified status (keys only):**
  - `backend/.env`: `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `GOOGLE_API_KEY`, `GEMINI_MODEL`, `CARTESIA_API_KEY`, `DEEPGRAM_API_KEY`, `AVATAR_API_KEY`, `DATABASE_URL`, `CLERK_ISSUER`, `CLERK_JWK_URL`, `ALLOW_ORIGINS` = all `<SET>`. Missing: `OPENAI_API_KEY`, `CARTESIA_MODEL`, `CARTESIA_VOICE_ID`, `RESUME_STORAGE_DIR`, `CLERK_AUDIENCE`.
  - `backend/livekit-agent/.env.local`: duplicate set of 7 LiveKit/AI keys `<SET>`.
  - `Frontend/.env`: `VITE_CLERK_PUBLISHABLE_KEY`, `VITE_LIVEKIT_URL` (unused), `VITE_API_URL` = all `<SET>`.
- **Findings:** Good — `.env` files are gitignored and NOT tracked in `git ls-files`. However, no `.env.example` templates exist (despite `README.md` referencing them), and duplicate keys exist across `backend/.env` and `backend/livekit-agent/.env.local`.
- **Severity:** **Medium**
- **Recommended change:** Add sanitized `.env.example` files for `backend/` and `Frontend/`; remove duplicate `backend/livekit-agent/.env.local` once consolidated; verify no secret values exist in git history (gitleaks/trufflehog recommended).
- **Dependencies:** `ARCH-08`.
- **Test required:** CI secret-scan check (e.g., gitleaks).

### SEC-10: Missing Exception Handling, Rate Limiting, Structured Logging & Observability
- **File paths:** `backend/main.py`, `backend/app/**/*.py`
- **Current implementation:** No global FastAPI exception handler (risks raw stack traces or inconsistent errors); uses `print(...)` across services and agents; no request IDs or correlation IDs; no rate limiting on upload/LLM/token endpoints; no readiness DB health check (only static ping); no error tracking.
- **Severity:** **Medium**
- **Recommended change:** Add global exception handlers returning sanitized JSON + request ID; switch all `print()` calls to structured `logging`; add `GET /api/health/ready` checking DB connectivity; add rate limiting (`slowapi` or reverse-proxy rules) on `/api/livekit/token`, `/api/candidates/me/resume`, `/api/practice/start`, `/api/practice/evaluate`.
- **Dependencies:** None.
- **Test required:** Test unhandled exception returns generic 500 JSON without traceback; readiness test passes with DB up and returns 503 with DB down.

### SEC-11: `practice.py` Missing Role Check & Potential Prompt Injection / Unbounded Inputs
- **File paths:** `backend/app/api/routes/practice.py`, `backend/app/schemas/practice.py`, `backend/app/api/routes/interviews.py`
- **Current implementation:** `require_candidate` is imported but unused in `practice.py` (any role can create practice sessions). `candidate_answer` in `PracticeAnswerSubmit` and `answer_text` in `AnswerAnalysisRequest` have no `max_length` limit (enables huge-token LLM cost attacks).
- **Severity:** **Medium**
- **Recommended change:** Add `max_length` bounds to all free-text Pydantic fields (e.g., `10_000` chars on answers, `150` chars on titles/roles); decide whether recruiters may access practice mode or enforce `require_candidate`.
- **Dependencies:** None.
- **Test required:** Validation tests asserting oversized `candidate_answer` / `answer_text` returns 422.

### SEC-12: Zero Automated Tests & Weak CI Pipeline
- **File path:** `.github/workflows/ci.yml`
- **Current implementation:**
  - **Verified:** Zero unit, integration, API, frontend, or AI eval tests exist anywhere in the repo (`backend/scratch/` contains only 3 manual scripts).
  - CI runs only `npm run build` and `python -m py_compile main.py` (it does NOT compile `app/`, run `eslint`, run tests, or check imports).
  - `pytest`, `ruff`, `alembic` are not installed in `backend/.venv`.
  - **Verified:** `npx eslint . --max-warnings 9999` currently fails with **25 errors**.
- **Severity:** **High**
- **Recommended change:** Add `pytest`, `pytest-asyncio`, `ruff`, `alembic` to dev dependencies; add Vitest/RTL to `Frontend`; update `.github/workflows/ci.yml` to run: backend `ruff` + `py_compile` across `main.py` and `app/` + `pytest`, frontend `npm run lint` + `npm run build` + `vitest`.
- **Dependencies:** None.
- **Test required:** CI workflow runs green on pull requests.

### SEC-13: Missing Audit Trail & PII Retention Enforcement
- **File paths:** `Frontend/src/pages/recruiter/SettingsPage.jsx` (line 112), `backend/app/models/`
- **Current implementation:** Settings UI tells recruiters *"Interview recordings and transcripts are retained for 90 days by default"*, but no retention job, deletion endpoint, or audit log exists.
- **Severity:** **Medium**
- **Recommended change:** Align UI copy with actual behavior until retention is built; add `audit_logs` table (for role changes, resume downloads, report views, hiring stage changes) and scheduled retention cleanup task before GA.
- **Dependencies:** `ATS-01`, `ATS-02`.
- **Test required:** Retention dry-run test verifying expired records are flagged/deleted without touching active records.

---

## 3. Severity Summary

| Severity | Count | Key Themes |
| --- | --- | --- |
| **Critical** | 6 | `unsafe_metadata` privilege escalation, unauth/unscoped interview/candidate/report routes, LiveKit token authz & identity spoofing, resume path traversal, PII/DB committed to Git |
| **High** | 3 | JWT audience/JWKS rotation, wildcard `*.vercel.app` CORS, missing tests & CI checks |
| **Medium** | 4 | Secrets `.env.example` / cleanup, logging/rate limiting, Pydantic `max_length` bounds, audit trail & retention copy |
| **Low** | 0 | — |
