import { useEffect, useRef } from 'react'
import { ClerkProvider, useAuth } from '@clerk/clerk-react'
import { Outlet, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { clerkConfig } from '../config/clerk'
import { setAuthTokenProvider } from '../api/axios'
import { clearAuthRole } from '../utils/authRole'

function ClerkTokenProvider() {
  const { getToken, isLoaded, isSignedIn, userId } = useAuth()
  const queryClient = useQueryClient()
  const prevUserIdRef = useRef(null)

  useEffect(() => {
    setAuthTokenProvider(async () => {
      try {
        return await getToken()
      } catch (error) {
        console.debug('Clerk token provider failed to get token', error)
        return null
      }
    })
    return () => setAuthTokenProvider(null)
  }, [getToken])

  // Clear cached backend profile/role whenever user signs out or switches accounts.
  useEffect(() => {
    if (!isLoaded) return
    const prevUserId = prevUserIdRef.current
    if (!isSignedIn || (prevUserId && prevUserId !== userId)) {
      queryClient.removeQueries({ queryKey: ['currentUser'] })
      if (!isSignedIn) {
        clearAuthRole()
      }
    }
    prevUserIdRef.current = isSignedIn ? userId : null
  }, [isLoaded, isSignedIn, userId, queryClient])

  return <Outlet />
}

/**
 * Clerk must sit inside React Router so path-based auth steps
 * (e.g. /auth/login/factor-one) sync via navigate instead of breaking back.
 */
export function ClerkRootLayout() {
  const navigate = useNavigate()

  return (
    <ClerkProvider
      publishableKey={clerkConfig.publishableKey}
      signInUrl={clerkConfig.signInUrl}
      signUpUrl={clerkConfig.signUpUrl}
      signInFallbackRedirectUrl={clerkConfig.signInFallbackRedirectUrl}
      signUpFallbackRedirectUrl={clerkConfig.signUpFallbackRedirectUrl}
      routerPush={(to) => navigate(to)}
      routerReplace={(to) => navigate(to, { replace: true })}
    >
      <ClerkTokenProvider />
    </ClerkProvider>
  )
}
