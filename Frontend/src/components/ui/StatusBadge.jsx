import { cn } from '../../utils/cn'

const statusStyles = {
  active: { label: 'Active', dot: 'bg-brand-primary', pill: 'bg-bg-brand text-brand-primary border-brand-primary/20' },
  open: { label: 'Open', dot: 'bg-brand-primary', pill: 'bg-bg-brand text-brand-primary border-brand-primary/20' },
  scheduled: { label: 'Scheduled', dot: 'bg-brand-primary', pill: 'bg-bg-brand text-brand-primary border-brand-primary/20' },
  in_progress: { label: 'In Progress', dot: 'bg-warning', pill: 'bg-warning/10 text-warning border-warning/25' },
  pending: { label: 'Pending', dot: 'bg-warning', pill: 'bg-warning/10 text-warning border-warning/25' },
  review: { label: 'Needs Review', dot: 'bg-warning', pill: 'bg-warning/10 text-warning border-warning/25' },
  maybe: { label: 'Maybe', dot: 'bg-warning', pill: 'bg-warning/10 text-warning border-warning/25' },
  completed: { label: 'Completed', dot: 'bg-success', pill: 'bg-success/10 text-success border-success/25' },
  recommended: { label: 'Recommended', dot: 'bg-success', pill: 'bg-success/10 text-success border-success/25' },
  highly_recommended: { label: 'Strongly Recommended', dot: 'bg-success', pill: 'bg-success/10 text-success border-success/25' },
  cancelled: { label: 'Cancelled', dot: 'bg-error', pill: 'bg-error/10 text-error border-error/25' },
  closed: { label: 'Closed', dot: 'bg-text-subtle', pill: 'bg-bg-subtle text-text-tertiary border-border-default' },
  rejected: { label: 'Not Selected', dot: 'bg-error', pill: 'bg-error/10 text-error border-error/25' },
  needs_improvement: { label: 'Needs Improvement', dot: 'bg-error', pill: 'bg-error/10 text-error border-error/25' },
  failed: { label: 'Failed', dot: 'bg-error', pill: 'bg-error/10 text-error border-error/25' },
  draft: { label: 'Draft', dot: 'bg-text-subtle', pill: 'bg-bg-subtle text-text-tertiary border-border-default' },
  processing: { label: 'Processing', dot: 'bg-accent-sky animate-pulse', pill: 'bg-accent-sky/10 text-accent-sky border-accent-sky/25' },
}

export function StatusBadge({ status, label, className }) {
  const key = String(status || '').toLowerCase().replaceAll(' ', '_')
  const cfg = statusStyles[key] || {
    label: status || 'Unknown',
    dot: 'bg-text-subtle',
    pill: 'bg-bg-subtle text-text-tertiary border-border-default',
  }
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap',
        cfg.pill,
        className,
      )}
    >
      <span className={cn('w-1.5 h-1.5 rounded-full shrink-0', cfg.dot)} aria-hidden="true" />
      {label || cfg.label}
    </span>
  )
}
