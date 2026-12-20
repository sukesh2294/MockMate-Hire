import { cn } from '../../utils/cn'

export function PageHeader({ title, subtitle, badge, actions, className }) {
  return (
    <div className={cn('flex flex-col sm:flex-row sm:items-end justify-between gap-4', className)}>
      <div className="space-y-1 min-w-0">
        {badge && <div className="mb-1">{badge}</div>}
        <h1 className="text-2xl sm:text-[1.75rem] font-semibold tracking-tight text-text-primary">
          {title}
        </h1>
        {subtitle && <p className="text-sm text-text-tertiary max-w-2xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  )
}
