import { useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { UserButton } from '@clerk/clerk-react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Menu,
  Search,
  LayoutDashboard,
  Video,
  Users,
  Sparkles,
  User,
  Settings,
} from 'lucide-react'
import { DashboardSidebar } from './DashboardSidebar'
import {
  Breadcrumb,
  CommandPalette,
  NotificationMenu,
  ThemeToggle,
} from '../components/ui'
import { cn } from '../utils/cn'

const SIDEBAR_STORAGE_KEY = 'mockmate-recruiter-sidebar-collapsed'

const ROUTE_TITLES = {
  '/recruiter/dashboard': 'Dashboard',
  '/recruiter/interviews': 'Interviews',
  '/recruiter/candidates': 'Candidates',
  '/recruiter/create-interview': 'Create Interview',
  '/profile': 'Profile',
  '/settings': 'Settings',
}

function getBreadcrumbs(pathname) {
  if (pathname.startsWith('/reports/')) {
    return [
      { label: 'Recruiter', to: '/recruiter/dashboard' },
      { label: 'Candidates', to: '/recruiter/candidates' },
      { label: 'Interview Report' },
    ]
  }
  const title = ROUTE_TITLES[pathname]
  if (title) {
    return pathname === '/recruiter/dashboard'
      ? [{ label: 'Recruiter' }, { label: 'Dashboard' }]
      : [{ label: 'Recruiter', to: '/recruiter/dashboard' }, { label: title }]
  }
  const fallback = pathname.split('/').filter(Boolean).pop()?.replace(/-/g, ' ') || 'Dashboard'
  return [{ label: 'Recruiter', to: '/recruiter/dashboard' }, { label: fallback }]
}

export function DashboardLayout() {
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

  const breadcrumbs = useMemo(() => getBreadcrumbs(location.pathname), [location.pathname])

  const paletteActions = useMemo(
    () => [
      { label: 'Dashboard', group: 'Overview', to: '/recruiter/dashboard', icon: LayoutDashboard, keywords: 'home analytics kpi' },
      { label: 'Interviews', group: 'Recruitment', to: '/recruiter/interviews', icon: Video, keywords: 'sessions jobs list' },
      { label: 'Candidates', group: 'Recruitment', to: '/recruiter/candidates', icon: Users, keywords: 'applicants reports scores' },
      { label: 'Create Interview', group: 'AI Tools', to: '/recruiter/create-interview', icon: Sparkles, keywords: 'new add schedule' },
      { label: 'Profile', group: 'Management', to: '/profile', icon: User, keywords: 'account user' },
      { label: 'Settings', group: 'Management', to: '/settings', icon: Settings, keywords: 'preferences config' },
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

      {/* Desktop Sidebar */}
      <aside
        className={cn(
          'hidden lg:flex flex-col border-r border-border-default bg-bg-card fixed inset-y-0 left-0 z-30 transition-[width] duration-200 ease-out',
          collapsed ? 'w-[4.25rem]' : 'w-64',
        )}
      >
        <DashboardSidebar collapsed={collapsed} onToggleCollapse={toggleCollapse} />
      </aside>

      {/* Mobile Drawer */}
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
              <DashboardSidebar mobile onClose={() => setSidebarOpen(false)} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main content shell */}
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
            <Breadcrumb items={breadcrumbs} className="capitalize" />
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

        <main id="main-content" className="flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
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
