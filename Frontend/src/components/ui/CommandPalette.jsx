import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowRight, Search } from 'lucide-react'
import { cn } from '../../utils/cn'

export function CommandPalette({ open, onClose, actions = [] }) {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const inputRef = useRef(null)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return actions
    return actions.filter(
      (a) =>
        a.label.toLowerCase().includes(q) ||
        a.group?.toLowerCase().includes(q) ||
        a.keywords?.toLowerCase().includes(q),
    )
  }, [actions, query])

  useEffect(() => {
    if (!open) return undefined
    const timer = window.setTimeout(() => {
      setQuery('')
      setActiveIndex(0)
      inputRef.current?.focus()
    }, 10)
    document.body.style.overflow = 'hidden'
    return () => {
      window.clearTimeout(timer)
      document.body.style.overflow = ''
    }
  }, [open])

  const execute = (item) => {
    if (!item) return
    onClose()
    if (item.onSelect) {
      item.onSelect()
    } else if (item.to) {
      navigate(item.to)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault()
      onClose()
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActiveIndex((prev) => (filtered.length ? (prev + 1) % filtered.length : 0))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveIndex((prev) => (filtered.length ? (prev - 1 + filtered.length) % filtered.length : 0))
    } else if (e.key === 'Enter' && filtered[activeIndex]) {
      e.preventDefault()
      execute(filtered[activeIndex])
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-[60] flex items-start justify-center pt-[14vh] px-4"
          role="dialog"
          aria-modal="true"
          aria-label="Command palette"
          onKeyDown={handleKeyDown}
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-brand-deep/45 backdrop-blur-[2px]"
            onClick={onClose}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: -8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: -8 }}
            transition={{ duration: 0.14 }}
            className="relative w-full max-w-xl rounded-2xl border border-border-default bg-bg-card shadow-xl overflow-hidden"
          >
            <div className="flex items-center gap-3 px-4 border-b border-border-default">
              <Search className="w-4 h-4 text-text-muted shrink-0" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value)
                  setActiveIndex(0)
                }}
                placeholder="Search pages or quick actions..."
                className="flex-1 h-12 bg-transparent text-sm text-text-primary placeholder:text-text-subtle focus:outline-none"
              />
              <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 rounded border border-border-default bg-bg-subtle text-[11px] font-medium text-text-muted">
                ESC
              </kbd>
            </div>

            <div className="max-h-80 overflow-y-auto p-2">
              {filtered.length === 0 ? (
                <p className="py-10 text-center text-sm text-text-muted">
                  No matching navigation actions.
                </p>
              ) : (
                <ul role="listbox" className="space-y-0.5">
                  {filtered.map((item, idx) => {
                    const Icon = item.icon
                    const isActive = idx === activeIndex
                    return (
                      <li key={`${item.group}-${item.label}`}>
                        <button
                          type="button"
                          role="option"
                          aria-selected={isActive}
                          onMouseEnter={() => setActiveIndex(idx)}
                          onClick={() => execute(item)}
                          className={cn(
                            'w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg text-left text-sm transition-colors',
                            isActive
                              ? 'bg-bg-brand text-brand-primary'
                              : 'text-text-secondary hover:bg-bg-subtle',
                          )}
                        >
                          <span className="flex items-center gap-3 min-w-0">
                            {Icon && <Icon className="w-4 h-4 shrink-0" />}
                            <span className="truncate font-medium">{item.label}</span>
                            {item.group && (
                              <span className="text-[11px] text-text-subtle hidden sm:inline">
                                {item.group}
                              </span>
                            )}
                          </span>
                          <ArrowRight className={cn('w-3.5 h-3.5 shrink-0', isActive ? 'opacity-100' : 'opacity-0')} />
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>

            <div className="px-4 py-2 border-t border-border-default bg-bg-subtle/60 flex items-center justify-between text-[11px] text-text-muted">
              <span>Navigation-level quick actions</span>
              <span>↑↓ navigate · ↵ open</span>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
