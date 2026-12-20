import { Link, NavLink } from 'react-router-dom'
import { useClerk, useUser } from '@clerk/clerk-react'
import {
  LayoutDashboard,
  Video,
  Users,
  Sparkles,
  User,
  Settings,
  Plus,
  X,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import { cn } from '../utils/cn'
import { BrandLogo, BrandMark } from '../components/brand/BrandLogo'
import { Button } from '../components/ui/Button'

const recruiterNavGroups = [
  {
    label: 'Overview',
    items: [
      { to: '/recruiter/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    ],
  },
  {
    label: 'Recruitment',
    items: [
      { to: '/recruiter/interviews', label: 'Interviews', icon: Video },
      { to: '/recruiter/candidates', label: 'Candidates', icon: Users },
    ],
  },
  {
    label: 'AI Tools',
    items: [
      { to: '/recruiter/create-interview', label: 'Create Interview', icon: Sparkles },
    ],
  },
  {
    label: 'Management',
    items: [
      { to: '/profile', label: 'Profile', icon: User },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
]

export function DashboardSidebar({
  collapsed = false,
  onToggleCollapse,
  mobile = false,
  onClose,
}) {
  const { user } = useUser()
  const { signOut } = useClerk()
  const isCollapsed = collapsed && !mobile

  const displayName = user?.fullName || user?.firstName || 'Recruiter'
  const email = user?.primaryEmailAddress?.emailAddress || ''

  return (
    <div className="flex flex-col h-full bg-bg-card">
      {/* Brand header */}
      <div
        className={cn(
          'flex items-center h-16 border-b border-border-default shrink-0',
          isCollapsed ? 'justify-center px-2' : 'justify-between px-4',
        )}
      >
        {isCollapsed ? (
          <Link to="/recruiter/dashboard" title="MockMate Hire" aria-label="MockMate Hire dashboard">
            <BrandMark size="sm" rounded="lg" />
          </Link>
        ) : (
          <BrandLogo
            to="/recruiter/dashboard"
            subtitle="Recruiter Portal"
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

      {/* Expand button when collapsed */}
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

      {/* Quick CTA */}
      <div className={cn('pt-4 pb-2 shrink-0', isCollapsed ? 'px-2' : 'px-3')}>
        <Link to="/recruiter/create-interview" onClick={() => mobile && onClose?.()}>
          {isCollapsed ? (
            <button
              type="button"
              title="New Interview"
              aria-label="New Interview"
              className="w-full h-9 rounded-lg bg-brand-primary text-white hover:bg-brand-dark transition-colors flex items-center justify-center shadow-xs"
            >
              <Plus className="w-4 h-4" />
            </button>
          ) : (
            <Button className="w-full justify-center" size="sm" icon={Plus}>
              New Interview
            </Button>
          )}
        </Link>
      </div>

      {/* Grouped Navigation */}
      <nav aria-label="Recruiter navigation" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-5">
        {recruiterNavGroups.map((group) => (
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
                  end={to === '/recruiter/dashboard'}
                  title={isCollapsed ? label : undefined}
                  aria-label={isCollapsed ? label : undefined}
                  onClick={() => mobile && onClose?.()}
                  className={({ isActive }) =>
                    cn(
                      'group relative flex items-center rounded-lg text-sm font-medium transition-colors',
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

      {/* Bottom user footer */}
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
