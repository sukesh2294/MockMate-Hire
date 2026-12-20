import { cn } from '../../utils/cn'

export function MetricCard({ label, value, suffix = '', helper, icon: Icon, className }) {
  return (
    <div
      className={cn(
        'bg-bg-card rounded-xl border border-border-default p-5 shadow-xs transition-all duration-150',
        'hover:border-border-strong hover:shadow-sm',
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-text-tertiary uppercase tracking-wide truncate">
            {label}
          </p>
          <p className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight text-text-primary tabular-nums">
            {value}
            {suffix && <span className="text-base font-medium text-text-tertiary ml-0.5">{suffix}</span>}
          </p>
        </div>
        {Icon && (
          <div className="w-9 h-9 rounded-lg bg-bg-brand text-brand-primary flex items-center justify-center shrink-0">
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
      {helper && <p className="mt-2.5 text-xs text-text-muted leading-snug">{helper}</p>}
    </div>
  )
}
