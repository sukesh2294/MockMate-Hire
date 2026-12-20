import { Link } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { cn } from '../../utils/cn'

export function Breadcrumb({ items = [], className }) {
  if (!items.length) return null
  return (
    <nav aria-label="Breadcrumb" className={cn('flex items-center gap-1.5 text-xs text-text-muted min-w-0', className)}>
      {items.map((item, idx) => {
        const isLast = idx === items.length - 1
        return (
          <span key={`${item.label}-${idx}`} className="flex items-center gap-1.5 min-w-0">
            {idx > 0 && <ChevronRight className="w-3.5 h-3.5 shrink-0 text-text-subtle" aria-hidden="true" />}
            {item.to && !isLast ? (
              <Link to={item.to} className="hover:text-text-primary transition-colors truncate">
                {item.label}
              </Link>
            ) : (
              <span className={cn('truncate', isLast && 'font-medium text-text-primary')}>
                {item.label}
              </span>
            )}
          </span>
        )
      })}
    </nav>
  )
}
