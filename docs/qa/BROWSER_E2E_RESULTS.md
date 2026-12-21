# MockMate Hire 2.0 — Browser E2E Results

**Date:** 2026-12-21
**Target:** Local dev servers (`http://127.0.0.1:5173` frontend, `http://127.0.0.1:8000` backend)
**Browser Automation:** Chrome DevTools MCP (`browser` subagent)

## Server Startup Verification (Verified Live)
- FastAPI backend started cleanly on `http://127.0.0.1:8000`.
  - `GET /api/health/ping` → **HTTP `200 OK`** (`{"status":"ok","message":"MockMate Hire backend is running"}`)
  - `GET /api/health/ready` → **HTTP `200 OK`** (`{"status":"ready","database":"ok","environment":"development","rss_mb":37.8}`)
  - `GET /api/me` (unauthenticated) → **HTTP `401`**
  - `GET /me` (unprefixed) → **HTTP `404`**
- Vite frontend dev server started cleanly on `http://127.0.0.1:5173` (`VITE v8.0.16 ready in 5835 ms`).
- Note: Both local dev servers were cleanly stopped after testing.

## Browser E2E Check Status

| # | Flow / Check | Status | Evidence / Blocker |
| --- | --- | --- | --- |
| 1 | Landing Page load + `/api/health/ping` check | BLOCKED | `chrome_devtools` MCP timed out (`context deadline exceeded`) waiting for Chrome remote debugging approval. |
| 2 | Hero `"Watch Demo"` scroll to `#how-it-works` | BLOCKED | No live browser connection (see blocker below). |
| 3 | FAQ `<details>`/`<summary>` expand/collapse | BLOCKED | No live browser connection. |
| 4 | Computed CSS `cursor: pointer` on primary buttons | BLOCKED | No live browser connection (static `@layer base` CSS fix + build verified). |
| 5 | `"Start Hiring"` → `RoleSelectionModal` → `/auth/signup?role=recruiter` Clerk UI | BLOCKED | No live browser connection. |
| 6 | `"Sign In"` → Candidate → `/auth/login?role=candidate` Clerk UI | BLOCKED | No live browser connection. |
| 7 | Direct `/recruiter/dashboard` signed-out redirect | BLOCKED | No live browser connection. |
| 8 | Direct `/candidate/dashboard` signed-out redirect | BLOCKED | No live browser connection. |
| 9 | Direct `/nonexistent-qa-route` → `/not-found` & Dashboard button | BLOCKED | No live browser connection. |
| 10 | Mobile viewport (~390x844) overflow & hamburger menu | BLOCKED | No live browser connection. |
| 11 | Authenticated Candidate E2E (OTP, Resume, Practice, LiveKit mic) | BLOCKED | Requires interactive Clerk OTP + browser mic permission + Chrome remote debugging approval. |
| 12 | Authenticated Recruiter E2E (OTP, Search, Pagination, CRUD, Reports) | BLOCKED | Requires interactive Clerk OTP + promoted recruiter DB row + Chrome remote debugging approval. |

## Exact Browser Blocker

`chrome_devtools failed to load: ... context deadline exceeded`

To unblock live browser E2E testing in a subsequent run:
1. Open Chrome and navigate to `chrome://inspect/#remote-debugging` to enable remote debugging.
2. Click **Allow** when Chrome prompts *"Allow remote debugging?"*.
3. Re-run the browser QA checklist against `http://127.0.0.1:5173` (and production after deploy).
4. Note: Python `playwright` is not installed in `backend/.venv`.
