# MockMate Hire 2.0 — End-to-End Test Report

**Date:** 2026-12-21
**Checkpoint:** Post `d501389` + cursor fix + role-based auth routing fix + `SearchInput`/`Pagination`/`question_count`/`Watch Demo` fixes.

## 1. Automated Backend Suite (`backend/.venv`)

Command:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -q
.\.venv\Scripts\ruff.exe check main.py app tests
.\.venv\Scripts\python.exe -m compileall -q main.py app
```

- **Result:** **`73 passed, 7 deselected, 3 warnings in 119.90s (0:01:59)`**; `ruff`: **`All checks passed!`**; `compileall`: exit code `0`.
- **Note:** 7 tests marked `live` (external Gemini/Deepgram/Cartesia/LiveKit network calls) are intentionally deselected in default offline runs so CI never depends on external APIs.

## 2. Frontend Checks (`Frontend/`)

Command:
```powershell
cd Frontend
npm run lint
npm run build
```

- **Result (post `SearchInput`/`Pagination`/`Watch Demo` fixes):** `eslint` exit code `0`; `vite build` succeeded in **`3.84s`**.
- **Node inline regression checks already verified:**
  - `axios.js` (`normalizeApiBaseUrl`, `api.getUri`, `Authorization: Bearer`, `subscribeAuthTokenProvider`) → `Frontend axios/auth checks PASSED`.
  - `authRole.js` (`normalizeRole`, `getAuthorizedDashboardPath`, `resolvePostAuthOutcome`, `persistAuthRole`/`clearAuthRole`, `buildAuthPath`) → `Frontend role routing checks PASSED`.

## 3. Git Integrity
- `git diff --check` → exit code `0` (verified across all modified files).

## 4. Known Untested / Blocked Live Paths
- Live production Clerk OTP login, Render memory stability under real voice sessions, live LiveKit WebRTC + STT/LLM/TTS, and live PostgreSQL/Supabase migration state cannot be verified locally and require manual smoke testing after deploying Render + Vercel.
