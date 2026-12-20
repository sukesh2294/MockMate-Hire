import { useEffect, useRef, useState } from 'react'
import { Bell } from 'lucide-react'
import { AnimatePresence, motion } from 'framer-motion'
import { IconButton } from './IconButton'

/** Honest notification center — displays zero fabricated alerts. */
export function NotificationMenu() {
  const [open, setOpen] = useState(false)
  const containerRef = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    const handleClick = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    const handleKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', handleClick)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handleClick)
      document.removeEventListener('keydown', handleKey)
    }
  }, [open])

  return (
    <div ref={containerRef} className="relative">
      <IconButton
        icon={Bell}
        label="Notifications"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((prev) => !prev)}
      />
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.98 }}
            transition={{ duration: 0.14 }}
            role="menu"
            className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-border-default bg-bg-card shadow-lg z-40 overflow-hidden"
          >
            <div className="px-4 py-3 border-b border-border-default flex items-center justify-between">
              <span className="text-sm font-semibold text-text-primary">Notifications</span>
              <span className="text-xs text-text-muted">All caught up</span>
            </div>
            <div className="px-6 py-10 text-center">
              <div className="w-10 h-10 rounded-full bg-bg-subtle flex items-center justify-center mx-auto mb-3">
                <Bell className="w-4 h-4 text-text-muted" />
              </div>
              <p className="text-sm font-medium text-text-primary">No new notifications</p>
              <p className="text-xs text-text-muted mt-1">
                Interview updates and activity alerts will appear here.
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
