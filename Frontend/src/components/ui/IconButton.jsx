import { cn } from '../../utils/cn'

export function IconButton({
  icon: Icon,
  label,
  variant = 'ghost',
  size = 'md',
  className,
  ...props
}) {
  const variants = {
    ghost: 'text-text-tertiary hover:bg-bg-subtle hover:text-text-primary',
    secondary: 'bg-bg-card border border-border-default text-text-secondary hover:bg-bg-subtle hover:text-text-primary',
    danger: 'text-error hover:bg-error/10',
  }
  const sizes = {
    sm: 'w-8 h-8',
    md: 'w-9 h-9',
    lg: 'w-10 h-10',
  }
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cn(
        'inline-flex items-center justify-center rounded-lg transition-colors duration-150 shrink-0 cursor-pointer',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-primary focus-visible:ring-offset-2',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    >
      {Icon && <Icon className="w-4 h-4" />}
    </button>
  )
}
