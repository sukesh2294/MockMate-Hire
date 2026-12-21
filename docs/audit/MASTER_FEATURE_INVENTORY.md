# MockMate Hire 2.0 — Master Feature Inventory

**Last Updated:** 2026-12-21
**Checkpoint:** Resumed from commit `d501389` + uncommitted cursor and role-based auth routing fixes (note: `MASTER_FEATURE_INVENTORY.md`, `END_TO_END_TEST_REPORT.md`, and `BUG_FIX_LOG.md` did not exist prior to this checkpoint and are established here).

## Status Legend
- **PASS** — Verified end-to-end in automated tests (offline/mocked where external APIs apply) or build checks.
- **PARTIAL** — Core code/offline tests verified; live external provider or production browser E2E pending.
- **BLOCKED** — Requires manual external dashboard configuration/credentials (Clerk, Render, Vercel, Supabase/PostgreSQL, Gemini/Deepgram/Cartesia/LiveKit).
- **NOT TESTED** — No end-to-end execution performed yet.

## Feature Matrix

| ID | Area | Feature | Frontend Route / File | Backend Endpoint / Service | Status | Evidence / Remaining Action |
| --- | --- | --- | --- | --- | --- | --- |
| F-01 | Public | Landing Page & Role Modal | `/` (`LandingPage.jsx`, `RoleSelectionModal.jsx`) | — | PARTIAL | `"Watch Demo"` now scrolls to `#how-it-works`. Unverified marketing stats/SOC 2 text still present in `LandingPage.jsx` / `mockData.js`. |
| F-02 | Auth | Clerk Login / Signup / OTP | `/auth/login/*`, `/auth/signup/*` | Clerk + `GET /api/me` | PARTIAL | API URL normalized to `/api`; token-provider race fixed; live OTP E2E pending deploy. |
| F-03 | Auth | Role Resolution & `/auth/callback` | `/auth/callback` (`RoleHomeRedirect.jsx`, `authRole.js`) | `auth_service.py` (`GET /api/me`) | PARTIAL | Centralized `normalize_role` (`hr`→`recruiter`), `userId`-scoped React Query cache, mismatch warning screen, `403` on invalid DB role. Pending DB promotion of recruiter account & Clerk `public_metadata` claim. |
| F-04 | Auth | Protected Routes & Cross-Role Guard | `ProtectedRoute.jsx` | `require_recruiter`, `require_candidate` | PASS | Cross-role access blocked cleanly (`403` backend, Access Restricted UI with Sign Out / Go to My Dashboard — no `/not-found` loop). |
| F-05 | Health | Ping & Readiness Probe | `BackendKeepAlive.jsx` | `GET /api/health/ping`, `GET /api/health/ready` | PASS | Returns DB status + non-secret `rss_mb`; duplicate `/api/health/ping` removed. |
| F-06 | Candidate | Candidate Dashboard | `/candidate/dashboard` | `GET /api/interviews/`, `/candidates/me/resumes`, `/practice/history` | PARTIAL | Checklist wired to real resume + practice history; `307` fixed; live browser E2E pending. |
| F-07 | Candidate | Resume Upload & Versioning | `/candidate/resume` | `POST /candidates/me/resume`, `GET /candidates/me/resumes`, `PUT .../activate` | PASS | Full backend auth, concurrency, ownership, and versioning tests pass. Client & server limit aligned to `5 MB`. |
| F-08 | Candidate | Candidate Portal Pre-Check | `/candidate/:id` (`CandidatePortalPage.jsx`) | `GET /api/interviews/{id}`, `POST /candidates/me/resume` | PARTIAL | Loads real interview role/title (removed hardcoded `"Frontend Developer role"`), blocks invalid/inactive interviews. Live media permission browser test pending. |
| F-09 | Candidate | Live Interview Room | `/interview/:id` (`InterviewRoomPage.jsx`) | `POST /interviews/{id}/sessions`, `POST /livekit/token`, `agent.py` | BLOCKED | Backend token/ownership tests & agent unit tests pass; real WebRTC audio/STT/LLM/TTS requires live Render worker + LiveKit/Deepgram/Cartesia/Gemini credentials. |
| F-10 | Candidate | AI Practice Start & Evaluate | `/candidate/practice` (`PracticeDashboardPage.jsx`) | `POST /practice/start`, `POST /practice/evaluate` | PARTIAL | Wired to centralized `AIClient` (Gemini/OpenAI), no fake heuristic fallback (`503` on failure), no orphan DB rows on failure; live Gemini check pending credentials. |
| F-11 | Candidate | Practice Analytics | `/candidate/practice` (`PracticeAnalytics.jsx`) | `GET /practice/analytics` | PASS | Fabricated defaults removed; honest empty state verified. |
| F-12 | Candidate | Practice Quizzes & Flashcards | `/candidate/practice` (`QuizFlashcards.jsx`) | `GET /practice/quizzes` | PASS | Served behind auth from backend quiz bank. |
| F-13 | Recruiter | Recruiter Dashboard & Charts | `/recruiter/dashboard` (`DashboardPage.jsx`) | `/interviews/dashboard/*` | PASS | Hardcoded mock activity/performance replaced with real SQL/Report aggregations (`[]` when empty). |
| F-14 | Recruiter | Interviews List, Search & Pagination | `/recruiter/interviews` (`InterviewsPage.jsx`) | `GET /api/interviews/` | PASS | Fixed `SearchInput` SyntheticEvent crash (`e.target.value`) and `Pagination` prop mismatch (`currentPage`/`onPageChange`), plus `307` redirect. |
| F-15 | Recruiter | Create Interview Wizard | `/recruiter/create-interview` (`CreateInterviewPage.jsx`) | `POST /api/interviews/` | PASS | Fixed `MissingGreenlet` eager load and silent 5-question cap (`question_count` up to 20 now honored). |
| F-16 | Recruiter | Candidates List, Search & Pagination | `/recruiter/candidates` (`CandidatesPage.jsx`) | `GET /api/candidates/` | PASS | Fixed `SearchInput` SyntheticEvent crash and `Pagination` prop mismatch, plus `307` redirect; scoped strictly to recruiter's owned interviews. |
| F-17 | Recruiter | Candidate Report | `/reports/:candidateId` (`ReportsPage.jsx`) | `GET /api/reports/{candidate_id}` | PARTIAL | Ownership/auth tests pass. Note: `scores`/`score_history` breakdown still derived from `overall_score` until per-question rubric storage is added. |
| F-18 | Recruiter | Profile Management | `/profile` (`ProfilePage.jsx`) | Clerk `<UserProfile />` | BLOCKED | Embedded Clerk component requires live Clerk production session to test end-to-end. |
| F-19 | Recruiter | Workspace Settings | `/settings` (`SettingsPage.jsx`) | Local `localStorage` | PARTIAL | Honest browser-local persistence; server-side settings model/API not yet implemented. |
| F-20 | UI/UX | Global Clickable Cursor & A11y | `index.css`, `Button`, `IconButton`, `Card`, `Dropdown`, `PracticeDashboardPage` | — | PASS | Fixed Tailwind v4 Preflight `cursor: default` on buttons; `not-allowed` on disabled; keyboard support on `Dropdown` and domain cards. |
| F-21 | Infra | Memory & LiveKit Worker Architecture | `agent.py`, `graph.py`, `config.py`, `session.py`, `main.py` | — | PARTIAL | Worker parent RSS dropped `208.6 MB → 156.3 MB`; `THREAD` executor + lazy `graph.py` + cached VAD + concurrency cap + shutdown cleanup tested offline. Live Render memory monitoring pending deploy. |
