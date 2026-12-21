import { useEffect } from 'react'
import { Navigate } from 'react-router-dom'
import { RedirectToSignIn, useAuth, useClerk } from '@clerk/clerk-react'
import { ShieldAlert } from 'lucide-react'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { LoadingScreen } from '../components/ui/Spinner'
import { ErrorState } from '../components/ui/ErrorState'
import { Button } from '../components/ui/Button'
import { clearAuthRole, getAuthorizedDashboardPath } from '../utils/authRole'

/**
 * Post-authentication landing route (/auth/callback).
 * Always waits for Clerk + /api/me and routes strictly by the backend-verified role,
 * never guessing /recruiter/dashboard and never silently redirecting to /not-found.
 */
export function RoleHomeRedirect() {
  const { isLoaded, isSignedIn } = useAuth()
  const { signOut } = useClerk()
  const { data: currentUser, isPending, isError, error, refetch } = useCurrentUser()

  const destination = currentUser ? getAuthorizedDashboardPath(currentUser.role) : null

  useEffect(() => {
    if (destination) {
      clearAuthRole()
    }
  }, [destination])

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
        <ErrorState
          title="Unable to verify your account"
          message={error?.message || 'We could not load your role permissions. Please try again.'}
          onRetry={() => refetch()}
        />
      </div>
    )
  }

  if (!destination) {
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
            <Button variant="outline" onClick={() => signOut({ redirectUrl: '/' })}>Sign Out</Button>
          </div>
        </div>
      </div>
    )
  }

  return <Navigate to={destination} replace />
}
