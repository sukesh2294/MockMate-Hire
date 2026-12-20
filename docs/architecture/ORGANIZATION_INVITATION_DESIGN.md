# MockMate Hire 2.0 — Organization Invitation Architecture Design

**Status:** Approved design (not yet migrated — scheduled for Sprint 2 ATS foundation)  
**Security context:** Replaces the removed Sprint 1 shared-secret endpoint (`POST /api/auth/provision-recruiter`). Only the CLI-only bootstrap (`backend/scripts/bootstrap_recruiter.py`) exists until this invitation workflow ships.

---

## 1. Design Principles

1. **Zero duplicate identity models:** Reuse the existing `users` table for all authenticated Clerk identities. Do not create a second recruiter/user table.
2. **Organization-scoped privilege:** Becoming a recruiter/interviewer is always granted *within an organization* via `organization_memberships`, never via global client-writable Clerk `unsafe_metadata` or shared HTTP secrets.
3. **Least privilege by default:** Self-signup creates a `users` row with default candidate access (`role = "candidate"`) and zero organization memberships.
4. **Fail closed & auditable:** Every privileged mutation records `actor_user_id`, `organization_id`, `created_at`, and target entity.

---

## 2. Proposed Tables (Additive, Zero Duplication)

### `organizations`
- `id` (PK, UUID string)
- `name` (str, not null)
- `slug` (str, unique, indexed, not null)
- `owner_user_id` (FK → `users.id`, not null)
- `status` (`"active"` | `"suspended"`, default `"active"`)
- `created_at`, `updated_at` (TZ-aware timestamps)

### `organization_memberships`
- `id` (PK, UUID string)
- `organization_id` (FK → `organizations.id`, indexed, not null)
- `user_id` (FK → `users.id`, indexed, not null)
- `role` (`"owner"` | `"admin"` | `"recruiter"` | `"interviewer"` | `"viewer"`)
- `status` (`"active"` | `"revoked"`, default `"active"`)
- `invited_by_user_id` (FK → `users.id`, nullable for org creator)
- `created_at`, `revoked_at`
- Unique constraint: `(organization_id, user_id)`

### `organization_invitations`
- `id` (PK, UUID string)
- `organization_id` (FK → `organizations.id`, indexed, not null)
- `email` (normalized lowercase str, indexed, not null)
- `role` (`"admin"` | `"recruiter"` | `"interviewer"` | `"viewer"` — **cannot invite `"owner"`**)
- `token_hash` (SHA-256 hex digest of raw invite token, unique, indexed, not null — **never store raw token**)
- `status` (`"pending"` | `"accepted"` | `"revoked"` | `"expired"`, default `"pending"`)
- `invited_by_user_id` (FK → `users.id`, not null)
- `accepted_by_user_id` (FK → `users.id`, nullable)
- `expires_at` (TZ-aware timestamp, e.g., `now + 7 days`, not null)
- `accepted_at`, `revoked_at`, `created_at`

---

## 3. Organization Ownership & Membership Roles

| Permission | `owner` | `admin` | `recruiter` | `interviewer` | `viewer` |
| --- | :---: | :---: | :---: | :---: | :---: |
| Transfer ownership / delete org | Yes | No | No | No | No |
| Invite/revoke `admin` | Yes | No | No | No | No |
| Invite/revoke `recruiter` / `interviewer` / `viewer` | Yes | Yes | No | No | No |
| Create/edit jobs & interviews | Yes | Yes | Yes | No | No |
| View org candidates & AI reports | Yes | Yes | Yes | Assigned only | Read-only |
| Submit recruiter feedback | Yes | Yes | Yes | Assigned only | No |

- Every organization always has **at least one active `owner`**. Ownership transfer executes inside one DB transaction (`new_owner` promoted, `old_owner` downgraded to `admin`).
- **Bootstrap:** First org owner is created via either an authenticated self-service `POST /api/organizations` onboarding flow (creating a brand-new org where caller is `owner` — cannot join any existing org!) or CLI `scripts/bootstrap_recruiter.py`.

---

## 4. Invitation Lifecycle & Token Security

```text
  [owner/admin creates invite]
              │
              ▼
         status = pending  ──(admin revokes)──►  status = revoked
              │
     (expires_at passed)──► status = expired
              │
   [recipient opens link & authenticates via Clerk]
              │
   (verify email matches + atomic single-use transaction)
              ▼
         status = accepted
         + create organization_memberships row
         + sync users.role (only if candidate and org role grants recruiter access)
```

### Token Generation & Storage
- Generate `raw_token = secrets.token_urlsafe(32)` (256 bits of CSPRNG entropy).
- Compute `token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()`.
- Store **only `token_hash`** in `organization_invitations`.
- Deliver `raw_token` solely in the invite link sent over TLS email: `https://<app>/invitations/accept?token=<raw_token>`.
- Never log `raw_token` or include it in API responses after creation.

### Expiration & Revocation
- Default TTL: **7 days** (configurable, max 30 days).
- Creating a new invite for the same `(organization_id, email)` automatically revokes prior `pending` invites for that pair.
- Acceptance checks `expires_at > now_utc()` strictly on the server.

### Single-Use Atomic Acceptance
Execute inside one SQL transaction with conditional update:
```sql
UPDATE organization_invitations
SET status = 'accepted', accepted_by_user_id = :uid, accepted_at = :now
WHERE token_hash = :hash
  AND status = 'pending'
  AND expires_at > :now
```
- Assert `rowcount == 1`. If `rowcount == 0`, reject with `409 Conflict` / `410 Gone` — prevents replay and concurrent double-acceptance race conditions.
- Compare presented email against verified Clerk email (`hmac.compare_digest` on lowercased, trimmed strings).

---

## 5. Email Verification Requirements

1. Acceptance endpoint **requires** an authenticated Clerk JWT (`get_current_user`).
2. Clerk must report the user's primary email as **verified** (`email_verified == true` or verified via Clerk Backend API check when email claim is absent from the JWT).
3. Verified user email **must match** `organization_invitations.email` (case-insensitive, trimmed). Reject mismatches with `403 Forbidden` (do **not** reveal the expected email address in the error response).

---

## 6. Tenant Isolation & Authorization Checks

- Add `ActiveOrgContext(user, organization_id, membership_role)` FastAPI dependency resolving the active org from header/path/query (e.g., `X-Organization-Id`) and verifying an **active** `organization_memberships` row exists in the DB.
- **No default global fallback:** Missing or invalid membership returns `403 Forbidden`.
- Every recruiter query (`jobs`, `interviews`, `candidates`, `applications`, `reports`, `chroma` RAG metadata filters) **must** include `.where(Model.organization_id == org_ctx.organization_id)`.
- Cross-tenant resource IDs return `404 Not Found` (avoiding resource-existence oracle leaks across organizations).
- Reuse `users` for authenticated identities and extend `candidates` strictly as an org-scoped ATS profile with nullable `user_id → users.id` (per `ATS_READINESS_AUDIT.md`).

---

## 7. Security Test Checklist (When Implemented in Sprint 2)
- Raw token never stored in DB or returned on list/get endpoints.
- Expired, revoked, and already-accepted tokens rejected (410/409).
- Concurrent double-accept race yields exactly 1 success and 1 failure.
- Wrong-email user or unverified-email user rejected (403).
- `recruiter` / `interviewer` cannot invite members or accept `owner` invites.
- Org A member receives 403/404 accessing any Org B resource or RAG chunk.
