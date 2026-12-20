import { useEffect, useMemo, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { UserButton, useClerk, useUser } from '@clerk/clerk-react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  LayoutDashboard,
  Sparkles,
  FileText,
  Menu,
  X,
  LogOut,
  Search,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import { BrandLogo, BrandMark } from '../components/brand/BrandLogo'
import {
  Breadcrumb,
  CommandPalette,
  NotificationMenu,
  ThemeToggle,
} from '../components/ui'
import { cn } from '../utils/cn'

const SIDEBAR_STORAGE_KEY = 'mockmate-candidate-sidebar-collapsed'

const candidateNavGroups = [
  {
    label: 'Overview',
    items: [
      { to: '/candidate/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    ],
  },
  {
    label: 'Interview',
    items: [
      { to: '/candidate/practice', label: 'Practice Interview', icon: Sparkles },
    ],
  },
  {
    label: 'Profile',
    items: [
      { to: '/candidate/resume', label: 'My Resume', icon: FileText },
    ],
  },
]

const ROUTE_TITLES = {
  '/candidate/dashboard': 'Dashboard',
  '/candidate/practice': 'Practice Interview',
  '/candidate/resume': 'My Resume',
}

function CandidateSidebar({ collapsed, onToggleCollapse, mobile, onClose }) {
  const { user } = useUser()
  const { signOut } = useClerk()
  const isCollapsed = collapsed && !mobile
  const displayName = user?.fullName || user?.firstName || 'Candidate'
  const email = user?.primaryEmailAddress?.emailAddress || ''

  return (
    <div className="flex flex-col h-full bg-bg-card">
      <div
        className={cn(
          'flex items-center h-16 border-b border-border-default shrink-0',
          isCollapsed ? 'justify-center px-2' : 'justify-between px-4',
        )}
      >
        {isCollapsed ? (
          <Link to="/candidate/dashboard" title="MockMate Hire" aria-label="MockMate Hire candidate dashboard">
            <BrandMark size="sm" rounded="lg" />
          </Link>
        ) : (
          <BrandLogo
            to="/candidate/dashboard"
            subtitle="Candidate Portal"
            nameClassName="text-sm"
          />
        )}

        {mobile ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation menu"
            className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-bg-subtle transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        ) : !isCollapsed && onToggleCollapse ? (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-bg-subtle transition-colors"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        ) : null}
      </div>

      {isCollapsed && onToggleCollapse && (
        <div className="flex justify-center pt-3">
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Expand sidebar"
            title="Expand sidebar"
            className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-bg-subtle transition-colors"
          >
            <PanelLeftOpen className="w-4 h-4" />
          </button>
        </div>
      )}

      <nav aria-label="Candidate navigation" className="flex-1 overflow-y-auto px-2.5 py-4 space-y-5">
        {candidateNavGroups.map((group) => (
          <div key={group.label}>
            {!isCollapsed && (
              <p className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-text-subtle">
                {group.label}
              </p>
            )}
            <div className="space-y-0.5">
              {group.items.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/candidate/dashboard'}
                  title={isCollapsed ? label : undefined}
                  aria-label={isCollapsed ? label : undefined}
                  onClick={() => mobile && onClose?.()}
                  className={({ isActive }) =>
                    cn(
                      'relative flex items-center rounded-lg text-sm font-medium transition-colors',
                      isCollapsed ? 'justify-center h-9 w-full' : 'gap-2.5 px-2.5 py-2',
                      isActive
                        ? 'bg-bg-brand text-brand-primary'
                        : 'text-text-tertiary hover:bg-bg-subtle hover:text-text-primary',
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && !isCollapsed && (
                        <span
                          aria-hidden="true"
                          className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r-full bg-brand-primary"
                        />
                      )}
                      <Icon className="w-4 h-4 shrink-0" />
                      {!isCollapsed && <span className="truncate">{label}</span>}
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className={cn('border-t border-border-default p-3 shrink-0', isCollapsed && 'px-2')}>
        {!isCollapsed ? (
          <div className="flex items-center gap-2.5 px-1.5 py-1.5 rounded-lg">
            <div className="w-8 h-8 rounded-full bg-bg-brand text-brand-primary flex items-center justify-center text-xs font-semibold shrink-0">
              {displayName.charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-text-primary truncate">{displayName}</p>
              {email && <p className="text-[11px] text-text-muted truncate">{email}</p>}
            </div>
            <button
              type="button"
              onClick={() => signOut({ redirectUrl: '/' })}
              title="Sign out"
              aria-label="Sign out"
              className="p-1.5 rounded-md text-text-muted hover:text-danger hover:bg-danger/10 transition-colors shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => signOut({ redirectUrl: '/' })}
            title="Sign out"
            aria-label="Sign out"
            className="w-full h-9 rounded-lg flex items-center justify-center text-text-muted hover:text-danger hover:bg-danger/10 transition-colors"
          >
            <LogOut className="w-4 h-4" />
          </button>
        )}
      </div>
    </div>
  )
}

export function CandidateLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => {
    if (typeof window === 'undefined') return false
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true'
  })
  const [paletteOpen, setPaletteOpen] = useState(false)
  const location = useLocation()

  const toggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next))
      return next
    })
  }

  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  const breadcrumbs = useMemo(() => {
    const label = ROUTE_TITLES[location.pathname] || 'Dashboard'
    return location.pathname === '/candidate/dashboard'
      ? [{ label: 'Candidate' }, { label: 'Dashboard' }]
      : [{ label: 'Candidate', to: '/candidate/dashboard' }, { label }]
  }, [location.pathname])

  const paletteActions = useMemo(
    () => [
      { label: 'Dashboard', group: 'Overview', to: '/candidate/dashboard', icon: LayoutDashboard, keywords: 'home interviews' },
      { label: 'Practice Interview', group: 'Interview', to: '/candidate/practice', icon: Sparkles, keywords: 'mock quiz flashcards' },
      { label: 'My Resume', group: 'Profile', to: '/candidate/resume', icon: FileText, keywords: 'upload pdf versions' },
    ],
    [],
  )

  return (
    <div className="flex min-h-screen bg-bg-base">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[80] focus:px-4 focus:py-2 focus:rounded-lg focus:bg-brand-primary focus:text-white focus:text-sm focus:font-medium"
      >
        Skip to main content
      </a>

      <aside
        className={cn(
          'hidden lg:flex flex-col border-r border-border-default bg-bg-card fixed inset-y-0 left-0 z-30 transition-[width] duration-200 ease-out',
          collapsed ? 'w-[4.25rem]' : 'w-64',
        )}
      >
        <CandidateSidebar collapsed={collapsed} onToggleCollapse={toggleCollapse} />
      </aside>

      <AnimatePresence>
        {sidebarOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.16 }}
              className="fixed inset-0 bg-brand-deep/45 backdrop-blur-[1px] z-40 lg:hidden"
              onClick={() => setSidebarOpen(false)}
            />
            <motion.aside
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
              className="fixed left-0 top-0 bottom-0 w-72 max-w-[85vw] bg-bg-card z-50 lg:hidden shadow-xl border-r border-border-default"
            >
              <CandidateSidebar mobile onClose={() => setSidebarOpen(false)} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      <div
        className={cn(
          'flex-1 flex flex-col min-h-screen min-w-0 transition-[margin] duration-200 ease-out',
          collapsed ? 'lg:ml-[4.25rem]' : 'lg:ml-64',
        )}
      >
        <header className="sticky top-0 z-20 h-16 flex items-center justify-between gap-4 px-4 sm:px-6 lg:px-8 bg-bg-card/90 backdrop-blur-md border-b border-border-default">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-2 -ml-2 rounded-lg text-text-tertiary hover:text-text-primary hover:bg-bg-subtle transition-colors"
            >
              <Menu className="w-5 h-5" />
            </button>
            <Breadcrumb items={breadcrumbs} />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Open command palette"
              className="hidden sm:flex items-center gap-2 h-9 px-3 rounded-lg border border-border-default bg-bg-base text-xs text-text-muted hover:text-text-primary hover:border-border-strong transition-colors"
            >
              <Search className="w-3.5 h-3.5" />
              <span>Quick jump…</span>
              <kbd className="ml-2 px-1.5 py-0.5 rounded bg-bg-card border border-border-default text-[10px] font-medium text-text-subtle">
                ⌘K
              </kbd>
            </button>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Quick search"
              className="sm:hidden p-2 rounded-lg text-text-tertiary hover:text-text-primary hover:bg-bg-subtle transition-colors"
            >
              <Search className="w-4 h-4" />
            </button>
            <NotificationMenu />
            <ThemeToggle />
            <div className="pl-1 ml-0.5 border-l border-border-default flex items-center">
              <UserButton afterSignOutUrl="/" />
            </div>
          </div>
        </header>

        <main id="main-content" className="flex-1 w-full max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
          <Outlet />
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        actions={paletteActions}
      />
    </div>
  )
}
