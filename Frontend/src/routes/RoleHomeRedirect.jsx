import { useEffect } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { RedirectToSignIn, useAuth, useClerk } from '@clerk/clerk-react'
import { useQueryClient } from '@tanstack/react-query'
import { ShieldAlert } from 'lucide-react'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { LoadingScreen } from '../components/ui/Spinner'
import { ErrorState } from '../components/ui/ErrorState'
import { Button } from '../components/ui/Button'
import {
  clearAuthRole,
  parseRoleFromSearch,
  resolvePostAuthOutcome,
} from '../utils/authRole'

/**
 * Post-authentication landing route (/auth/callback).
 * Always waits for Clerk + /api/me and resolves navigation strictly from the
 * backend-verified role. Never silently redirects a Recruiter/HR login to
 * /candidate/dashboard and never guesses a default role.
 */
export function RoleHomeRedirect() {
  const location = useLocation()
  const { isLoaded, isSignedIn } = useAuth()
  const { signOut } = useClerk()
  const queryClient = useQueryClient()
  const { data: currentUser, isPending, isError, error, refetch } = useCurrentUser()

  const intendedRole = parseRoleFromSearch(location.search)
  const outcome = currentUser
    ? resolvePostAuthOutcome({ backendRole: currentUser.role, intendedRole })
    : null

  useEffect(() => {
    if (outcome?.type === 'redirect') {
      clearAuthRole()
    }
  }, [outcome?.type])

  const handleSignOut = async () => {
    queryClient.removeQueries({ queryKey: ['currentUser'] })
    clearAuthRole()
    await signOut({ redirectUrl: '/' })
  }

  if (!isLoaded) {
    return <LoadingScreen message="Checking authentication..." />
  }

  if (!isSignedIn) {
    return <RedirectToSignIn />
  }

  if (isPending) {
    return <LoadingScreen message="Loading your workspace..." />
  }

  if (isError || !currentUser) {
    return (
      <div className="min-h-screen bg-bg-base flex items-center justify-center p-6">
        <div className="space-y-4 text-center">
          <ErrorState
            title="Unable to verify your account"
            message={error?.message || 'We could not load your role permissions. Please try again.'}
            onRetry={() => refetch()}
          />
          <Button variant="outline" onClick={handleSignOut}>Sign Out</Button>
        </div>
      </div>
    )
  }

  if (outcome.type === 'role_mismatch') {
    return (
      <div className="min-h-screen bg-bg-base flex items-center justify-center p-6">
        <div className="max-w-lg w-full text-center space-y-5 rounded-2xl border border-border-default bg-bg-card p-8 shadow-sm">
          <div className="w-12 h-12 rounded-2xl bg-warning/10 text-warning flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-semibold text-text-primary">Recruiter access is not enabled for this account</h1>
            <p className="text-sm text-text-muted leading-relaxed">
              You signed in through <strong className="text-text-primary">Recruiter / HR</strong> login, but your verified account role in MockMate Hire is currently <strong className="text-text-primary">Candidate</strong>.
            </p>
            <p className="text-xs text-text-subtle leading-relaxed">
              For security, roles cannot be changed from the browser. An administrator must grant the recruiter role in the database or server-controlled Clerk <code className="px-1 py-0.5 rounded bg-bg-subtle">public_metadata.role</code>.
            </p>
          </div>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Link to={outcome.destination} onClick={() => clearAuthRole()}>
              <Button variant="secondary">Continue to Candidate Dashboard</Button>
            </Link>
            <Button variant="outline" onClick={handleSignOut}>Sign Out</Button>
          </div>
        </div>
      </div>
    )
  }

  if (outcome.type === 'unresolved') {
    return (
      <div className="min-h-screen bg-bg-base flex items-center justify-center p-6">
        <div className="max-w-md w-full text-center space-y-5 rounded-2xl border border-border-default bg-bg-card p-8 shadow-sm">
          <div className="w-12 h-12 rounded-2xl bg-warning/10 text-warning flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-semibold text-text-primary">Account role unavailable</h1>
            <p className="text-sm text-text-muted">
              Your account is signed in, but its workspace role could not be determined. Please contact an administrator.
            </p>
          </div>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Button variant="secondary" onClick={() => refetch()}>Try Again</Button>
            <Button variant="outline" onClick={handleSignOut}>Sign Out</Button>
          </div>
        </div>
      </div>
    )
  }

  return <Navigate to={outcome.destination} replace />
}
