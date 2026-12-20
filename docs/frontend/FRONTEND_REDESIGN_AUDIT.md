# MockMate Hire 2.0 — Frontend Redesign Audit (Phase 0)

**Date:** 2026-12-20  
**Scope:** Complete pre-redesign inspection of `Frontend/` (`React 19.2.6`, `Vite 8.0.12`, `Tailwind CSS 4.3.0`, `@clerk/clerk-react 5.61.8`, `@tanstack/react-query 5.101.0`, `framer-motion 12.40.0`, `lucide-react 1.17.0`, `recharts 3.8.1`).

---

## 1. Existing Architecture & Routes

- **Entry:** `Frontend/index.html` → `src/main.jsx` → `src/App.jsx` (`QueryClientProvider` + `BackendKeepAlive` + `ToastProvider` + `ErrorBoundary` + `RouterProvider`).
- **Auth & API:** `ClerkRootLayout.jsx` (`ClerkProvider` + `useEffect` token provider registration) → `src/api/axios.js` (Bearer JWT interceptor) → `src/services/api/{candidate,interview,practice}Service.js`, `src/services/livekit/livekitService.js`.
- **Routes (`src/routes/index.jsx`):**
  - Public: `/`, `/auth/login/*`, `/auth/signup/*`, legacy redirects `/login*`, `/signup*`, `/not-found`.
  - Authenticated (`candidate` or `recruiter`): `/candidate/:id` (portal/onboarding), `/interview/:id` (LiveKit room).
  - Candidate (`ProtectedRoute allowedRoles={['candidate']}`): `/candidate/dashboard`, `/candidate/practice` *(new real route planned: `/candidate/resume` backed by Batch 2 versioning endpoints)*.
  - Recruiter (`ProtectedRoute allowedRoles={['recruiter']}`): `/recruiter/dashboard`, `/recruiter/interviews`, `/recruiter/create-interview`, `/recruiter/candidates`, `/reports/:candidateId`, `/profile`, `/settings`.

## 2. Clerk SDK Branding Inspection (`@clerk/clerk-react@5.61.8`)

Verified in `node_modules/@clerk/clerk-react` TypeScript declarations:
- **Supported `appearance.layout` options:** `logoPlacement: 'none'`, `socialButtonsPlacement: 'top'`, `showOptionalFields: false`, `unsafe_disableDevelopmentModeWarnings: true`.
- **Supported `appearance.variables` & `appearance.elements`:** full design-token theming (colors, fonts, radii, inputs, buttons, borders).
- **Not supported in v5.61.8 types:** `hideClerkBadge` is absent. Removing the `"Secured by Clerk"` footer attribution is controlled by Clerk's **instance/plan configuration in the Clerk Dashboard**, not client CSS. No CSS hacks will be used to obscure mandatory attribution.

## 3. Verified UI/UX Gaps Identified

1. **Brand identity:** `BrandLogo.jsx` says `"MockMate"` instead of `"MockMate Hire"`; login page shows unstyled default Clerk card with excessive whitespace and visible Clerk dev-mode badge.
2. **Color & tokens:** `tokens.css` uses `#5b52e8`/`#7b2fff`/`#c026d3` with inconsistent gradients rather than the refined enterprise palette (`#635BFF`, `#17172B`, `#8B7CFF`, `#F8F9FC`, `#FFFFFF`, `#171923`, `#687083`, `#E8EAF0`, `#16A36A`, `#E5A12B`, `#DC5555`). No dark-mode token set, no `prefers-reduced-motion` guard.
3. **Navigation shell:** Recruiter sidebar (`DashboardSidebar.jsx`) is non-collapsible, duplicates `/recruiter/dashboard` (`Dashboard` & `Analytics`), has no command palette, no breadcrumbs, no notifications, no profile dropdown/logout trigger. Candidate layout lacks sidebar/resume link.
4. **Dashboards:** Recruiter `DashboardPage.jsx` displays zero-trend percentages (`0%` arrows) even without historical data; lacks greeting, date, real onboarding checklist, and empty states on charts/tables. Candidate `CandidateDashboardPage.jsx` lacks resume status, real version history shortcut, and onboarding checklist.
5. **Interview & Candidate management:** No status tabs, sorting, or pagination in `InterviewsPage.jsx` or `CandidatesPage.jsx`.
6. **Resume management:** No dedicated resume version history UI despite Batch 2 backend endpoints (`GET /api/candidates/me/resumes`, `PUT /api/candidates/me/resumes/{id}/activate`). `ResumeUpload.jsx` uses native `alert()` and lacks drag-and-drop.
7. **Interview room:** Needs refined studio framing, clear permission/error recovery states, and confirmation modal before ending session (while keeping LiveKit logic untouched).
8. **Reports:** Needs executive summary card, clearer evidence-based disclaimer emphasizing human decision-making, and empty/fallback handling.

## 4. Available Real Backend Endpoints (No Endpoints Invented)

- `GET /api/me`
- `GET/POST /api/interviews`, `GET/PUT/DELETE /api/interviews/{id}`, `POST /api/interviews/{id}/sessions`, `POST /api/interviews/{id}/analysis`
- `GET /api/interviews/dashboard/{stats,activity,performance,recent-interviews,recent-candidates,interview-candidates,ranking}`
- `GET /api/candidates/`, `POST /api/candidates/me/resume`, `GET /api/candidates/me/resumes`, `GET /api/candidates/me/resumes/{version_id}`, `PUT /api/candidates/me/resumes/{version_id}/activate`
- `GET /api/reports/{candidate_id}`
- `POST /api/livekit/token`
- `POST /api/practice/{start,evaluate}`, `GET /api/practice/{history,analytics,quizzes}`

## 5. Planned Redesign Scope (Zero New Dependencies)

Reuse installed `tailwindcss@4`, `framer-motion`, `lucide-react`, `recharts`, `react-hook-form`, `@tanstack/react-query`, `@clerk/clerk-react`, `@livekit/components-react`. Deliver Phases 1–9 cleanly with `npm run lint` and `npm run build` verification.
