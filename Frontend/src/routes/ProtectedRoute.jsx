import { Navigate } from 'react-router-dom'
import { SignedIn, SignedOut, RedirectToSignIn, useAuth } from '@clerk/clerk-react'
import { useCurrentUser } from '../hooks/useCurrentUser'
import { LoadingScreen } from '../components/ui/Spinner'
import { ErrorState } from '../components/ui/ErrorState'

export function ProtectedRoute({ children, allowedRoles = [] }) {
  const { isLoaded, isSignedIn } = useAuth()
  const { data: currentUser, isLoading, isError, error, refetch } = useCurrentUser()

  if (!isLoaded) {
    return <LoadingScreen message="Checking authentication..." />
  }

  if (!isSignedIn) {
    return <RedirectToSignIn />
  }

  if (isLoading) {
    return <LoadingScreen message="Loading your profile..." />
  }

  // Fail closed when profile/role verification fails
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

  if (allowedRoles.length && !allowedRoles.includes(currentUser.role)) {
    return <Navigate to="/not-found" replace />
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
