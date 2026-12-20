# Production Authentication Failure — Root Cause & Fix Report

**Date:** 2026-12-20
**Affected Production URL:** `https://mock-mate-hire.vercel.app/candidate/dashboard`
**Observed Error:** `"Unable to verify your account"` / `"Not Found"` with `"Try Again"` button.
**Status:** Root cause confirmed, minimal fix implemented and verified locally. **Pending Vercel redeploy (and env var update) for production verification.**

---

## 1. Exact Root Cause

The deployed Vercel frontend is configured with `VITE_API_URL` **missing the `/api` suffix** (e.g. `https://mockmate-hire.onrender.com` instead of `https://mockmate-hire.onrender.com/api`).

The Render backend mounts `api_router` strictly under `prefix="/api"`, exposing **`GET /api/me`** (not `GET /me`). Because `VITE_API_URL` lacked `/api`, `api.get('/me')` resolved to **`GET /me`**, which FastAPI rejected with **HTTP `404 Not Found`**.

A **second, latent lifecycle issue** introduced in commit `63fed19` was also identified: `ClerkRootLayout.jsx` moved `setAuthTokenProvider(...)` into a parent `useEffect`. Because React invokes child `useEffect` hooks before parent `useEffect` hooks, `useCurrentUser()` could fire its initial `GET /api/me` request before `tokenProvider` was registered (sending an unauthenticated request and risking a transient `401` on direct reload).

---

## 2. Evidence from Frontend

- **`Frontend/src/hooks/useCurrentUser.js`** (line 37 before edit): Calls `api.get('/me')` whenever `isLoaded && isSignedIn`.
- **`Frontend/src/api/axios.js`** (line 10 before edit):
  ```js
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api'
  ```
  Did **not** normalize missing `/api` or trailing slashes.
- **`Frontend/src/components/system/BackendKeepAlive.jsx`** (lines 4, 15 before edit):
  ```js
  const apiUrl = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api').replace(/\/$/, '')
  await fetch(`${apiUrl}/health/ping`, ...)
  ```
  Directly explains why Render logged `GET /health/ping` instead of `GET /api/health/ping`.
- **`Frontend/src/routes/ProtectedRoute.jsx`** (lines 24–34):
  Fails closed when `useCurrentUser()` errors, displaying `title="Unable to verify your account"` and `message={error?.message}` (`"Not Found"` from FastAPI's JSON `{"detail": "Not Found"}`).
- **All other API services** (`candidateService.js`, `interviewService.js`, `practiceService.js`, `livekitService.js`) also use relative paths without `/api` (`/candidates`, `/interviews`, `/reports/...`, `/practice/...`, `/livekit/token`), so they all depend on `baseURL` ending in `/api`.
- **`Frontend/.env`** (local dev): Has `VITE_API_URL` configured with `/api` (not echoed here; secret values omitted).
- **Clerk integration check:**
  - `ClerkProvider` wraps React Router routes in `Frontend/src/layouts/ClerkRootLayout.jsx`.
  - `ClerkTokenProvider` attaches `Authorization: Bearer <token>` via `axios.js` request interceptor when `tokenProvider` is registered.
  - `ProtectedRoute` waits for Clerk `isLoaded` and `isSignedIn`, then fetches the backend user profile and enforces `allowedRoles`.

---

## 3. Evidence from Backend

- **`backend/main.py`** (lines 46–52):
  ```python
  app.include_router(api_router, prefix="/api")

  @app.get("/health/ping")
  @app.get("/api/health/ping")
  async def ping():
      return {"status": "ok", "message": "pong"}
  ```
- **`backend/app/api/routes/__init__.py`** (line 7):
  ```python
  router.include_router(auth.router, tags=["auth"])
  ```
- **`backend/app/api/routes/auth.py`** (line 9):
  ```python
  @router.get("/me", response_model=UserRead)
  async def read_current_user(current_user: UserRead = Depends(get_current_user)) -> UserRead:
      return current_user
  ```
- **Registered FastAPI routes (verified directly via `main.app.routes`):**
  - `GET /api/me` — **exists** (canonical current-user endpoint).
  - `GET /me`, `GET /api/auth/me`, `GET /api/users/me`, `GET /api/candidates/me` — **do not exist**.
  - `GET /health/ping` and `GET /api/health/ping` — **both exist**.
- **Backend authentication (`backend/app/services/auth_service.py`):**
  - Verifies Clerk RS256 JWTs against JWKS (`CLERK_JWK_URL`), checks `issuer` (`CLERK_ISSUER`), optional `audience` (`CLERK_AUDIENCE`), and refreshes JWKS once on key rotation.
  - Resolves roles strictly from server-controlled `public_metadata.role` (ignoring `unsafe_metadata`, generic `metadata`, and top-level `role`), defaulting new users to `"candidate"`.
  - Does not self-promote existing users.
  - Returns `UserRead` (`id`, `email`, `first_name`, `last_name`, `role`), matching what `ProtectedRoute.jsx` expects.

---

## 4. Evidence from Render Logs

```text
INFO: Uvicorn running on http://0.0.0.0:10000
INFO: Application startup complete.
INFO: GET /health/ping HTTP/1.1 200 OK
INFO: GET /me HTTP/1.1 404 Not Found
INFO: GET /health/ping HTTP/1.1 200 OK
INFO: GET /me HTTP/1.1 404 Not Found
```

- `GET /health/ping` (NOT `/api/health/ping`) returned `200 OK` because `@app.get("/health/ping")` is registered directly on `app` in `backend/main.py`.
- `GET /me` (NOT `/api/me`) returned `404 Not Found` because `api_router` is mounted only under `/api`.
- The browser displayed `"Not Found"` from FastAPI's JSON response body, which also indicates the response passed CORS checks for `https://mock-mate-hire.vercel.app`.

---

## 5. Did the Frontend Redesign Cause the Regression?

**No — the UI/UX redesign code itself did not change `/me` or `axios.js`.**

Git history confirms the exact timeline:

| Commit | Date | Change | Effect |
| --- | --- | --- | --- |
| `c783a5a` | 2026-06-17 | Initial setup | `backend/main.py` mounted `api_router` only at `/api`. |
| `d0b2333` | 2026-09-08 | Workaround | Added duplicate root mount `app.include_router(api_router)` alongside `prefix="/api"`, masking Vercel's missing `/api` suffix on `VITE_API_URL`. |
| `63fed19` | 2026-12-20 | `update : v2.0.0` (bundled redesign + Sprint 2 backend hardening) | 1. Removed the dual root mount in `backend/main.py` (per `ARCH-06` in `docs/audit/PROJECT_ARCHITECTURE_AUDIT.md`, which only verified local `Frontend/.env`).<br>2. Changed `ProtectedRoute.jsx` to fail closed on profile verification errors instead of silently ignoring failed `/me` requests.<br>3. Moved `setAuthTokenProvider(...)` into `useEffect` in `ClerkRootLayout.jsx` (introducing a latent mount-order race condition). |

Neither `Frontend/src/api/axios.js` nor `Frontend/src/hooks/useCurrentUser.js` was modified in `63fed19`. `LoginPage.jsx` and `SignupPage.jsx` only updated copy, badge placement, and `appearance={clerkAppearance}`.

---

## 6. Files Changed

- `Frontend/src/api/axios.js`
- `Frontend/src/components/system/BackendKeepAlive.jsx`
- `Frontend/src/hooks/useCurrentUser.js`
- `Frontend/src/routes/ProtectedRoute.jsx`
- `backend/tests/test_auth.py`
- `docs/production/PRODUCTION_AUTH_FAILURE_ROOT_CAUSE.md` (this report)

**Not modified (strict scope respected):**
- `backend/main.py` and route registrations (no duplicate `/me` endpoint added)
- `backend/app/services/auth_service.py` / Clerk authentication architecture
- Database schema / Alembic migrations
- `backend/app/agents/graph.py` / LiveKit logic
- UI layout / styling

---

## 7. Minimal Fix Implemented

1. **Normalize API Base URL (`Frontend/src/api/axios.js`):**
   - Added `normalizeApiBaseUrl(rawUrl)` which trims whitespace, strips trailing slashes, falls back to `http://localhost:8000/api` when unset, and appends `/api` if not already ending with `/api`.
   - Exported `API_BASE_URL` and used it for Axios `baseURL` (so `/me`, `/candidates/...`, `/interviews/...`, `/reports/...`, `/practice/...`, and `/livekit/token` always target `/api/...`).
   - Verified `normalizeApiBaseUrl` preserves `/api` for `https://mockmate-hire.onrender.com`, `https://mockmate-hire.onrender.com/`, `https://mockmate-hire.onrender.com/api`, `https://mockmate-hire.onrender.com/api/`, and hostnames containing `api` (e.g. `https://myapi.example.com`).
2. **Single Source of Truth for Keep-Alive (`Frontend/src/components/system/BackendKeepAlive.jsx`):**
   - Reused `API_BASE_URL` from `axios.js`, sending pings to `${API_BASE_URL}/health/ping` (`GET /api/health/ping`).
3. **Eliminate Clerk Token Provider Mount Race (`Frontend/src/api/axios.js`, `Frontend/src/hooks/useCurrentUser.js`, `Frontend/src/routes/ProtectedRoute.jsx`):**
   - Added `hasAuthTokenProvider()` and `subscribeAuthTokenProvider(listener)` in `axios.js`.
   - In `useCurrentUser.js`, subscribed via `useSyncExternalStore` and gated the query on `enabled: isLoaded && isSignedIn && tokenReady` so `GET /api/me` never fires before Clerk's `tokenProvider` is attached.
   - In `ProtectedRoute.jsx`, switched loading check from `isLoading` to TanStack Query v5 `isPending` so the UI shows `"Loading your profile..."` during the brief initial wait instead of flashing `"Unable to verify your account"`.
4. **Expanded Backend Auth Route Tests (`backend/tests/test_auth.py`):**
   - Added tests for unprefixed `GET /me` returning `404`, `/health/ping` and `/api/health/ping` returning `200`, unauthenticated `GET /api/me` returning `401`, invalid JWT returning `401`, authenticated candidate/recruiter `GET /api/me` returning `200` with expected roles, missing DB user auto-provisioning as `"candidate"` (ignoring `unsafe_metadata.role`), missing `sub` returning `401`, and cross-role `403` enforcement on protected candidate/recruiter routes.

---

## 8. Tests and Verification Results

### Backend (`backend/.venv`)
- `pytest -q`: **55 passed, 7 deselected** (14.60s)
- `ruff check main.py app tests`: **All checks passed!**
- `python -m compileall -q main.py app`: **Exit code 0**

### Frontend (`Frontend/`)
- `npm run lint`: **Exit code 0** (0 errors)
- `npm run build`: **Exit code 0** (`vite build` succeeded in 3.46s)
- Inline Node check (`axios.js` `normalizeApiBaseUrl`, `api.getUri`, `Authorization: Bearer` header attachment, and `subscribeAuthTokenProvider` lifecycle): **`Frontend axios/auth checks PASSED`**.

### Automated Browser / Live Production Verification
- Production login and dashboard flow have **not** yet been verified live because the fix must be deployed to Vercel first. Do not treat production as fixed until post-deployment verification succeeds.

---

## 9. Deployment Requirements

- **Vercel Frontend:** **Deployment REQUIRED.**
  - Deploy the updated `Frontend/` code.
  - Also update the Vercel production (and preview, if used) environment variable **`VITE_API_URL`** to:
    ```text
    https://mockmate-hire.onrender.com/api
    ```
    (no trailing slash) so environment configuration matches `Frontend/.env.example` and `README.md`.
- **Render Backend:** **No code change or redeploy required** for this fix (assuming `ALLOW_ORIGINS` / `ALLOW_ORIGIN_REGEX` already includes `https://mock-mate-hire.vercel.app` and Clerk/DB env vars are unchanged).

### Post-Deployment Verification Checklist
1. Check Render logs show `GET /api/health/ping HTTP/1.1 200 OK` and `GET /api/me HTTP/1.1 200 OK` (no `GET /me 404 Not Found`).
2. Candidate login → redirects to `/candidate/dashboard` and loads without error.
3. Recruiter login → redirects to `/recruiter/dashboard` and loads without error.
4. Refresh `/candidate/dashboard` and `/recruiter/dashboard` while authenticated → succeeds on first request without `401`/`404` flash.
5. Logout → redirects to sign-in / public page; protected routes redirect to sign-in.
6. Expired/invalid session → fails closed with sign-in prompt or retryable error.
7. Cross-role check → candidate visiting recruiter route (and vice versa) is redirected to `/not-found` and backend returns `403`.

---

## 10. Remaining Risks

- **Vercel preview deployments & CORS:** `backend/main.py` now uses `settings.ALLOW_ORIGINS` plus optional `settings.ALLOW_ORIGIN_REGEX`. If preview URLs (`https://*.vercel.app`) are used, verify `ALLOW_ORIGIN_REGEX` is set on Render.
- **Role redirect default in `clerk.js` / `authRole.js`:** `signInFallbackRedirectUrl` and `getRedirectUrlForRole` default to `/recruiter/dashboard` when no role query parameter or stored role is present; a candidate signing in without selecting the candidate role lands on `/recruiter/dashboard` and gets redirected to `/not-found` by `ProtectedRoute`. This is a pre-existing UX behavior outside the scope of this `404` investigation.
- **Production verification pending:** Because live Vercel env vars and Clerk dashboard configuration were not accessed directly during this local investigation, re-verify the full auth journey after deploying to Vercel.
