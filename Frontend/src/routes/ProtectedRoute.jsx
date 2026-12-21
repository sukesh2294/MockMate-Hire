import { Link } from 'react-router-dom'
import { SignedIn, SignedOut, RedirectToSignIn, useAuth, useClerk } from '@clerk/clerk-react'
import { useQueryClient } from '@tanstack/react-query'
import { ShieldAlert } from 'lucide-react'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { LoadingScreen } from '../components/ui/Spinner'
import { ErrorState } from '../components/ui/ErrorState'
import { Button } from '../components/ui/Button'
import { clearAuthRole, getAuthorizedDashboardPath, normalizeRole } from '../utils/authRole'

export function ProtectedRoute({ children, allowedRoles = [] }) {
  const { isLoaded, isSignedIn } = useAuth()
  const { signOut } = useClerk()
  const queryClient = useQueryClient()
  const { data: currentUser, isPending, isError, error, refetch } = useCurrentUser()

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
    return <LoadingScreen message="Loading your profile..." />
  }

  // Fail closed when profile/role verification fails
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

  const canonicalRole = normalizeRole(currentUser.role)
  const ownDashboard = getAuthorizedDashboardPath(canonicalRole)
  if (allowedRoles.length && (!canonicalRole || !ownDashboard || !allowedRoles.includes(canonicalRole))) {
    const roleLabel = canonicalRole ? canonicalRole.charAt(0).toUpperCase() + canonicalRole.slice(1) : 'Unrecognized'
    return (
      <div className="min-h-screen bg-bg-base flex items-center justify-center p-6">
        <div className="max-w-md w-full text-center space-y-5 rounded-2xl border border-border-default bg-bg-card p-8 shadow-sm">
          <div className="w-12 h-12 rounded-2xl bg-warning/10 text-warning flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-semibold text-text-primary">Access restricted</h1>
            <p className="text-sm text-text-muted">
              You are signed in with the <strong className="text-text-primary">{roleLabel}</strong> role, which does not have permission to open this page.
            </p>
          </div>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            {ownDashboard && (
              <Link to={ownDashboard}>
                <Button variant="primary">Go to My Dashboard</Button>
              </Link>
            )}
            <Button variant="outline" onClick={handleSignOut}>
              Sign Out
            </Button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <>
      <SignedIn>{children}</SignedIn>
      <SignedOut>
        <RedirectToSignIn />
      </SignedOut>
    </>
  )
}
