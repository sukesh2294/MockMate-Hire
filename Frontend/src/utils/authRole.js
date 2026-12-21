/** Canonical roles supported by the backend authorization model. */
export const AUTH_ROLES = ['recruiter', 'candidate']

const ROLE_ALIASES = {
  candidate: 'candidate',
  recruiter: 'recruiter',
  hr: 'recruiter',
}

const AUTH_ROLE_STORAGE_KEY = 'mockmate-auth-role'

/**
 * Normalize raw role strings into canonical roles ('recruiter' | 'candidate').
 * Returns null for missing or unrecognized values (never silently defaults to 'candidate').
 */
export function normalizeRole(rawRole) {
  if (typeof rawRole !== 'string') return null
  const cleaned = rawRole.trim().toLowerCase()
  return ROLE_ALIASES[cleaned] || null
}

/** Remember selected login role hint across Clerk multi-step auth (never used for authorization). */
export function persistAuthRole(role) {
  const normalized = normalizeRole(role)
  if (normalized) {
    sessionStorage.setItem(AUTH_ROLE_STORAGE_KEY, normalized)
  }
}

export function clearAuthRole() {
  sessionStorage.removeItem(AUTH_ROLE_STORAGE_KEY)
}

function readStoredRole() {
  return normalizeRole(sessionStorage.getItem(AUTH_ROLE_STORAGE_KEY))
}

/** Parse login role hint from URL search params, falling back to session storage. */
export function parseRoleFromSearch(search) {
  const role = normalizeRole(new URLSearchParams(search).get('role'))
  if (role) return role
  return readStoredRole()
}

/** Strict authorized dashboard path for a backend-verified role (never guesses a default). */
export function getAuthorizedDashboardPath(role) {
  const normalized = normalizeRole(role)
  if (normalized === 'recruiter') return '/recruiter/dashboard'
  if (normalized === 'candidate') return '/candidate/dashboard'
  return null
}

/** Post-auth redirect route that resolves the user's real dashboard from /api/me. */
export const POST_AUTH_CALLBACK_PATH = '/auth/callback'

/** Post-auth destination hint for each role (always verified against /api/me on callback). */
export function getRedirectUrlForRole(role) {
  return getAuthorizedDashboardPath(role) || POST_AUTH_CALLBACK_PATH
}

/**
 * Decide post-OTP navigation strictly from the backend-verified role.
 * Never grants elevated access from client hints, and never silently dumps an
 * explicit Recruiter/HR login onto the Candidate dashboard without warning.
 */
export function resolvePostAuthOutcome({ backendRole, intendedRole }) {
  const canonicalBackend = normalizeRole(backendRole)
  const canonicalIntended = normalizeRole(intendedRole)

  if (!canonicalBackend) {
    return { type: 'unresolved', destination: null, backendRole: null, intendedRole: canonicalIntended }
  }

  if (canonicalIntended === 'recruiter' && canonicalBackend === 'candidate') {
    return {
      type: 'role_mismatch',
      destination: '/candidate/dashboard',
      backendRole: canonicalBackend,
      intendedRole: canonicalIntended,
    }
  }

  return {
    type: 'redirect',
    destination: getAuthorizedDashboardPath(canonicalBackend),
    backendRole: canonicalBackend,
    intendedRole: canonicalIntended,
  }
}

/** Human-readable label shown on auth screens. */
export function getRoleLabel(role) {
  const normalized = normalizeRole(role)
  if (normalized === 'candidate') return 'Candidate'
  if (normalized === 'recruiter') return 'Recruiter / HR'
  return null
}

/** Preserve role when linking between login and signup. */
export function buildAuthPath(basePath, role) {
  const normalized = normalizeRole(role)
  return normalized ? `${basePath}?role=${normalized}` : basePath
}
