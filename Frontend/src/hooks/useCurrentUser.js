import { useSyncExternalStore } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useAuth } from '@clerk/clerk-react'
import { api, hasAuthTokenProvider, subscribeAuthTokenProvider } from '../api/axios'

export function useCurrentUser() {
  const { isLoaded, isSignedIn, userId } = useAuth()
  const tokenReady = useSyncExternalStore(
    subscribeAuthTokenProvider,
    hasAuthTokenProvider,
    () => false,
  )

  return useQuery({
    // Scope cache strictly by Clerk userId so switching accounts never reuses a stale role.
    queryKey: ['currentUser', userId],

    queryFn: async () => {
      const response = await api.get('/me')
      return response.data
    },

    enabled: isLoaded && isSignedIn && Boolean(userId) && tokenReady,
    retry: (failureCount, error) => {
      // Do not retry unauthorized or forbidden role failures
      const msg = String(error?.message || '').toLowerCase()
      if (msg.includes('401') || msg.includes('403') || msg.includes('invalid') || msg.includes('not configured')) {
        return false
      }
      return failureCount < 1
    },
    staleTime: 1000 * 60,
  })
}
