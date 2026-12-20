import { Search, X } from 'lucide-react'
import { cn } from '../../utils/cn'

export function SearchInput({ value, onChange, placeholder = 'Search...', className, ...props }) {
  return (
    <div className={cn('relative', className)}>
      <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
      <input
        type="search"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className={cn(
          'w-full h-9 pl-9 pr-8 rounded-lg border border-border-default bg-bg-card text-sm text-text-primary',
          'placeholder:text-text-subtle transition-colors duration-150',
          'hover:border-border-strong focus:border-brand-primary focus:outline-none focus:ring-2 focus:ring-brand-primary/15',
        )}
        {...props}
      />
      {value && (
        <button
          type="button"
          onClick={() => onChange?.({ target: { value: '' } })}
          aria-label="Clear search"
          className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-text-subtle hover:text-text-primary rounded"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  )
}
