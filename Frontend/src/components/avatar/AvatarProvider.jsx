import { useMemo, useState } from 'react'
import { AvatarContext } from './avatarContext'

export function AvatarProvider({ children }) {
  const [status, setStatus] = useState('idle')
  const [muted, setMuted] = useState(false)
  const [connected, setConnected] = useState(true)

  const value = useMemo(
    () => ({
      status,
      muted,
      connected,
      setStatus,
      setMuted,
      setConnected,
      toggleMute: () => setMuted((prev) => !prev),
      setIdle: () => setStatus('idle'),
      setListening: () => setStatus('listening'),
      setSpeaking: () => setStatus('speaking'),
      setThinking: () => setStatus('thinking'),
    }),
    [status, muted, connected],
  )

  return <AvatarContext.Provider value={value}>{children}</AvatarContext.Provider>
}
