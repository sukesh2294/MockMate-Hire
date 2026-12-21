# MockMate Hire 2.0 — Final Release Checklist

**Date:** 2026-12-21
**Status:** **NOT READY FOR UNATTENDED RELEASE** until items under *Blocking Manual Actions* are completed and verified live.

## Automated & Local Checks
- [x] Offline backend suite (`pytest -q`) — **`75 passed, 7 deselected, 3 warnings in 101.23s (0:01:41)`**.
- [x] Live external provider suite (`pytest -m live -v`) — **`7 passed, 75 deselected, 2 warnings in 37.99s`** (Gemini LLM, Gemini embeddings, Deepgram STT, Cartesia TTS, LiveKit token/room parsing, provider config checks).
- [x] Live Gemini text (`6.4s`), structured Pydantic (`1.6s`), and concurrent (`6.8s`) probes — **`PASSED`**.
- [x] Backend lint (`ruff check main.py app tests`) — **`All checks passed!`**.
- [x] Backend compile (`python -m compileall -q main.py app`) — exit code `0`.
- [x] Frontend lint (`npm run lint`) — exit code `0`.
- [x] Frontend production build (`npm run build`) — succeeded (`vite build` in `3.65s`).
- [x] Git whitespace check (`git diff --check`) — exit code `0`.
- [x] Live DB CRUD + cross-tenant/cross-user `403` security check — `PASSED`.
- [x] Sequential create/delete memory stability check (`105.2 → 105.4 MB`) — `PASSED`.
- [x] Live `GET /api/health/ping` (`200`), `/api/health/ready` (`200`), `/api/me` (`401`), `/me` (`404`) — `PASSED`.
- [x] Live Deepgram STT (`200`), Cartesia TTS (`200`), Gemini Embeddings (`200`), Gemini REST (`200` in `8.1s`) — `PASSED`.
- [x] Zero secrets printed, zero production data altered, zero commits/pushes executed.

## Blocking Manual Actions Before Release
- [x] **Fix Gemini async gRPC hang in `LangChainLLMBackend`** — resolved via bounded `ThreadPoolExecutor` + sync `transport="rest"` `invoke()` (`7/7` live tests passing; text `6.4s`, structured `1.6s`, concurrent `6.8s`).
- [ ] **Promote existing Recruiter/HR account in production DB:**
  `python -m scripts.bootstrap_recruiter --user-id <recruiter_users_id> --confirm`
- [ ] **Clerk Dashboard:** Add `{ "public_metadata": "{{user.public_metadata}}" }` to **Sessions → Customize session token**, and assign `{ "role": "recruiter" }` in server-controlled **Public metadata** for recruiter/HR accounts.
- [ ] **Render:** Deploy backend (recommended: separate **Web Service** `uvicorn main:app --host 0.0.0.0 --port $PORT` with health check `/api/health/ready` and **Background Worker** `python -m app.agents.agent start` using `LIVEKIT_JOB_EXECUTOR=thread`, `LIVEKIT_MAX_CONCURRENT_JOBS=1` on 512 MB).
- [ ] **Vercel:** Deploy frontend and confirm `VITE_API_URL=https://mockmate-hire.onrender.com/api` (no trailing slash).
- [ ] **Live Browser E2E Verification** (blocked locally by `chrome_devtools` MCP timeout): verify Landing, Watch Demo, FAQ, cursor styles, mobile menu, Candidate OTP → `/candidate/dashboard`, Recruiter OTP → `/recruiter/dashboard`, cross-role **Access restricted**, refresh persistence, Resume upload (<5 MB), Search & Pagination on Candidates/Interviews, Create Interview (12 questions), Practice Mode, and LiveKit voice session.
- [ ] **Cleanup / Content Follow-ups:** Remove unverified marketing claims (`"SOC 2 compliant"`, `"92% Eval Accuracy"`) in `LandingPage.jsx` / `mockData.js`; decide whether to archive orphaned `backend/livekit-agent/`; plan Sprint 2 per-question rubric storage and server-side workspace settings API.
