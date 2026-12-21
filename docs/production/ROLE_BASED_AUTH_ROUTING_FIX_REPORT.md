# MockMate Hire 2.0 — Role-Based Authentication & Dashboard Routing Fix Report

**Date:** 2026-12-21
**Production URL:** `https://mock-mate-hire.vercel.app`
**Issue:** Recruiter/HR login redirected to `/candidate/dashboard` after Clerk OTP verification.

---

## 1. Exact Root Causes

1. **Primary (DB + Clerk JWT Metadata): Existing & newly provisioned Recruiter/HR accounts are stored as `role = 'candidate'`:**
   - Verified directly in local DB (`SELECT role, COUNT(*) FROM users GROUP BY role` → `[('candidate', 2)]`, zero recruiters).
   - Verified by live production behavior: after `/auth/callback` routed strictly by `GET /api/me`, the Recruiter/HR account went directly to `/candidate/dashboard` — proving `GET /api/me` returned `role: "candidate"`.
   - Clerk's default session JWT does **not** include `public_metadata` unless explicitly added in **Clerk Dashboard → Sessions → Customize session token** (`{"public_metadata": "{{user.public_metadata}}"}`).
   - Existing DB rows are intentionally **never** self-promoted from JWT claims (`backend/app/services/auth_service.py`), so accounts provisioned as `'candidate'` remain `'candidate'` until promoted by an administrator via `python -m scripts.bootstrap_recruiter --user-id <id> --confirm`.
2. **Backend role normalization gap (`backend/app/services/auth_service.py`):**
   - `extract_trusted_role()` only accepted exact lowercase `"recruiter"` or `"candidate"`. Valid trusted values like `"Recruiter"`, `"HR"`, or `"hr"` in `public_metadata.role` or legacy DB rows were silently dropped to `"candidate"`.
3. **Frontend cross-account cache leak (`Frontend/src/hooks/useCurrentUser.js`, `ClerkRootLayout.jsx`):**
   - `useCurrentUser()` used an unscoped `queryKey: ['currentUser']` with a 2-minute `staleTime`, and logout/account-switch never cleared the cached user object. Switching from a candidate to a recruiter reused the cached `candidate` role!
4. **Silent mismatch redirect (`Frontend/src/routes/RoleHomeRedirect.jsx`):**
   - When a user explicitly logged in through **Recruiter / HR** login and `/api/me` returned `role: "candidate"`, `/auth/callback` silently dropped them onto `/candidate/dashboard` with no explanation that their backend account lacks recruiter access.

---

## 2. Files Inspected

- Frontend: `Frontend/src/hooks/useCurrentUser.js`, `Frontend/src/layouts/ClerkRootLayout.jsx`, `Frontend/src/utils/authRole.js`, `Frontend/src/routes/RoleHomeRedirect.jsx`, `Frontend/src/routes/ProtectedRoute.jsx`, `Frontend/src/routes/index.jsx`, `Frontend/src/pages/auth/LoginPage.jsx`, `Frontend/src/pages/auth/SignupPage.jsx`, `Frontend/src/components/ui/RoleSelectionModal.jsx`, `Frontend/src/config/clerk.js`, `Frontend/src/api/axios.js`, `Frontend/src/components/system/BackendKeepAlive.jsx`.
- Backend: `backend/app/services/auth_service.py`, `backend/app/api/deps.py`, `backend/app/api/routes/auth.py`, `backend/app/schemas/user.py`, `backend/scripts/bootstrap_recruiter.py`, `backend/app/api/routes/interviews.py`, `backend/app/api/routes/livekit.py`, `backend/app/api/routes/reports.py`, `backend/app/services/candidate_service.py`.

---

## 3. Files Modified

- `backend/app/services/auth_service.py`
- `backend/tests/test_auth.py`
- `Frontend/src/utils/authRole.js`
- `Frontend/src/hooks/useCurrentUser.js`
- `Frontend/src/layouts/ClerkRootLayout.jsx`
- `Frontend/src/routes/RoleHomeRedirect.jsx`
- `Frontend/src/routes/ProtectedRoute.jsx`
- `docs/production/ROLE_BASED_AUTH_ROUTING_FIX_REPORT.md` (this report)

No changes to `graph.py`, AI/LiveKit modules, database schema, migrations, or local user records.

---

## 4. Before vs After Authentication Flow

- **Before:** OTP verified → `/auth/callback` read unscoped `['currentUser']` cache → backend only matched exact lowercase `"recruiter"`/`"candidate"` (dropping `"HR"`/`"Recruiter"` and missing `public_metadata` silently to `"candidate"`) → silently auto-redirected Recruiter/HR login straight to `/candidate/dashboard`.
- **After:** OTP verified → `/auth/callback` waits for Clerk `isLoaded`, `userId`, token provider, and fresh `['currentUser', userId]` fetch from `GET /api/me` → normalizes canonical roles (`hr`/`HR`/`Recruiter` → `recruiter`, `candidate` → `candidate`, unknown → `null`/`403`) → redirects recruiters to `/recruiter/dashboard`, candidates to `/candidate/dashboard`, stops with an explicit **Recruiter access is not enabled for this account** screen when an explicit Recruiter/HR login resolves to backend `candidate` role (never silently auto-redirecting), and shows **Account role unavailable** for unrecognized roles. Logout/account switches clear the `currentUser` cache and `sessionStorage` role hint.

---

## 5. Role Resolution Rules

- **Recruiter / HR (`recruiter`):** Resolved strictly from DB `users.role` (normalized) or, on initial provisioning only, server-controlled Clerk `public_metadata.role` (`recruiter` / `hr`, case-insensitive). Never from `unsafe_metadata`, `localStorage`, `sessionStorage`, email domain, or request body.
- **Candidate (`candidate`):** Resolved from DB `users.role` or initial provisioning when `public_metadata.role` is `"candidate"` or absent (preserving existing candidate signup).
- **Unknown / invalid role:** Backend logs a warning on unknown `public_metadata.role` and returns HTTP `403` on invalid DB `users.role`; frontend never silently defaults unknown roles to `candidate`.

---

## 6. Dashboard Redirect Implementation

Centralized in `Frontend/src/utils/authRole.js`:
- `normalizeRole(rawRole)`
- `getAuthorizedDashboardPath(role)` (`/recruiter/dashboard`, `/candidate/dashboard`, or `null`)
- `resolvePostAuthOutcome({ backendRole, intendedRole })` returning `'redirect' | 'role_mismatch' | 'unresolved'`

Consumed by `RoleHomeRedirect.jsx` (`/auth/callback`) and `ProtectedRoute.jsx` (all protected routes).

---

## 7. Backend Authorization Summary

All backend role checks remain strictly enforced via `require_recruiter`, `require_candidate`, and explicit `current_user.role` ownership checks (`interviews.py`, `candidates.py`, `reports.py`, `livekit.py`). No security boundary was weakened. Invalid DB role values now fail closed with HTTP `403`.

Note: `backend/app/api/routes/practice.py` currently uses `get_current_user` (accessible to any authenticated user), while frontend `/candidate/*` routes restrict UI access to `allowedRoles={['candidate']}`. This was left unchanged to avoid breaking existing practice API behavior.

---

## 8. Tests & Verification Results

- **Frontend (`Frontend/`):**
  - `npm run lint` → exit code `0`
  - `npm run build` → succeeded (`vite build` in `25.52s`)
  - Inline Node regression check (`normalizeRole`, `getAuthorizedDashboardPath`, `resolvePostAuthOutcome` for candidate/recruiter/HR/mismatch/unknown/null, `persistAuthRole`/`clearAuthRole`, `buildAuthPath`) → **`Frontend role routing checks PASSED`**
- **Backend (`backend/.venv`):**
  - `pytest -q` → **`73 passed, 7 deselected, 3 warnings in 229.60s (0:03:49)`**
  - `ruff check main.py app tests` → **`All checks passed!`**
  - `python -m compileall -q main.py app` → exit code `0`
  - Added tests for `normalize_role`, trusted `public_metadata.role: "HR"`, blocked `unsafe_metadata.role: "HR"`, legacy DB `role="HR"` normalization, and invalid DB `role="unknown"` → HTTP `403`.
- **Git:** `git diff --check` → exit code `0`.

---

## 9. Required Manual Production Configuration (No Secrets Printed)

Because existing database accounts are **never** self-promoted from JWT claims:

1. **Promote your existing Recruiter/HR account in the production database:**
   ```powershell
   python -m scripts.bootstrap_recruiter --user-id <recruiter_users_id> --confirm
   ```
   *(Run from `backend/` with production `DATABASE_URL`, or update that specific row's `users.role` to `'recruiter'` via your trusted database admin console. Never promote candidate accounts.)*
2. **Clerk Dashboard (for future Recruiter/HR signups):**
   - Go to **Sessions → Customize session token** and add:
     ```json
     { "public_metadata": "{{user.public_metadata}}" }
     ```
   - On each recruiter/HR user in Clerk Dashboard, set **Public metadata** (server-controlled, NOT Unsafe metadata) to:
     ```json
     { "role": "recruiter" }
     ```
3. **Vercel:** Deploy the updated frontend and verify `VITE_API_URL` is `https://mockmate-hire.onrender.com/api` (no trailing slash).
4. **Render:** Deploy the updated backend so `HR`/case-insensitive normalization, logging, and `403` invalid-role guard are live.

---

## 10. Manual Production Verification Checklist

| Test account | Expected result |
| --- | --- |
| Candidate account | Redirects to `/candidate/dashboard` |
| Recruiter/HR account (after DB promotion / Clerk `public_metadata`) | Redirects to `/recruiter/dashboard` |
| Unpromoted account using Recruiter/HR login | Shows **Recruiter access is not enabled for this account** (no silent redirect to `/candidate/dashboard`) |
| Candidate opens `/recruiter/dashboard` | Shows **Access restricted** screen with **Go to My Dashboard** (not `/not-found` and no access) |
| Recruiter refreshes `/recruiter/dashboard` | Remains on `/recruiter/dashboard` |
| Sign out of Candidate → Sign in as Recruiter | Fetches fresh `/api/me` for new `userId` (no stale candidate cache) |

---

## 11. Remaining Risks

- Live production login has **not** yet been tested after this fix; it depends on promoting the existing recruiter row in the production DB and deploying both Render and Vercel.
- Any candidate attempting to use `/candidate/dashboard` via a recruiter account will see **Access restricted** (expected behavior enforcing strict role boundaries).
