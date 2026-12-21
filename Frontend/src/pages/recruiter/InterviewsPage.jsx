import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Plus, Clock, HelpCircle, Video, ArrowUpDown } from 'lucide-react'
import {
  Button,
  Card,
  PageHeader,
  SearchInput,
  StatusBadge,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
  Pagination,
  SkeletonTable,
  EmptyState,
  ErrorState,
} from '../../components/ui'
import { interviewService } from '../../services/api/interviewService'

const STATUS_TABS = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'Active' },
  { id: 'scheduled', label: 'Scheduled' },
  { id: 'pending', label: 'Pending' },
  { id: 'completed', label: 'Completed' },
]

const PAGE_SIZE = 10

export default function InterviewsPage() {
  const navigate = useNavigate()
  const [interviews, setInterviews] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [sortBy, setSortBy] = useState('role')
  const [sortDir, setSortDir] = useState('asc')
  const [page, setPage] = useState(1)
  const [refreshKey, setRefreshKey] = useState(0)

  const handleRetry = useCallback(() => {
    setLoading(true)
    setError(null)
    setRefreshKey((k) => k + 1)
  }, [])

  useEffect(() => {
    let active = true
    interviewService
      .getInterviews()
      .then((data) => {
        if (active) setInterviews(Array.isArray(data) ? data : [])
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed to load interviews')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return interviews
      .filter((item) => {
        if (statusFilter !== 'all' && (item.status || '').toLowerCase() !== statusFilter) {
          return false
        }
        if (!q) return true
        return (
          item.role?.toLowerCase().includes(q) ||
          item.title?.toLowerCase().includes(q) ||
          item.experience_level?.toLowerCase().includes(q)
        )
      })
      .sort((a, b) => {
        let av = a[sortBy]
        let bv = b[sortBy]
        if (sortBy === 'questions') {
          av = Array.isArray(a.questions) ? a.questions.length : 0
          bv = Array.isArray(b.questions) ? b.questions.length : 0
        }
        if (typeof av === 'number' || typeof bv === 'number') {
          return sortDir === 'asc' ? (av || 0) - (bv || 0) : (bv || 0) - (av || 0)
        }
        return sortDir === 'asc'
          ? String(av || '').localeCompare(String(bv || ''))
          : String(bv || '').localeCompare(String(av || ''))
      })
  }, [interviews, search, statusFilter, sortBy, sortDir])

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const paginated = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  const toggleSort = (key) => {
    if (sortBy === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(key)
      setSortDir('asc')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interviews"
        description="Manage, filter, and review all your AI screening interviews."
        actions={
          <Link to="/recruiter/create-interview">
            <Button icon={Plus}>Create Interview</Button>
          </Link>
        }
      />

      {/* Status filter tabs & search */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div
          role="tablist"
          aria-label="Filter interviews by status"
          className="flex flex-wrap items-center gap-1 p-1 rounded-lg bg-bg-subtle border border-border-default w-fit"
        >
          {STATUS_TABS.map((tab) => {
            const count =
              tab.id === 'all'
                ? interviews.length
                : interviews.filter((i) => (i.status || '').toLowerCase() === tab.id).length
            const active = statusFilter === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setStatusFilter(tab.id)
                  setPage(1)
                }}
                className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors inline-flex items-center gap-1.5 ${
                  active
                    ? 'bg-bg-card text-text-primary shadow-xs'
                    : 'text-text-muted hover:text-text-primary'
                }`}
              >
                {tab.label}
                <span className="text-[11px] text-text-subtle tabular-nums">{count}</span>
              </button>
            )
          })}
        </div>

        <SearchInput
          placeholder="Search by role or level…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          className="w-full md:w-72"
        />
      </div>

      {loading ? (
        <SkeletonTable />
      ) : error ? (
        <ErrorState title="Could not load interviews" message={error} onRetry={handleRetry} />
      ) : filtered.length === 0 ? (
        <Card>
          <EmptyState
            icon={Video}
            title={search || statusFilter !== 'all' ? 'No matching interviews' : 'No interviews yet'}
            description={
              search || statusFilter !== 'all'
                ? 'Try clearing your search or switching to another status tab.'
                : 'Create your first AI screening interview to generate a shareable link.'
            }
            actionLabel={search || statusFilter !== 'all' ? undefined : 'Create Interview'}
            action={
              search || statusFilter !== 'all'
                ? undefined
                : () => navigate('/recruiter/create-interview')
            }
          />
        </Card>
      ) : (
        <Card padding={false} className="overflow-hidden">
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort('role')}
                      className="inline-flex items-center gap-1 hover:text-text-primary transition-colors"
                    >
                      Role <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </TableHead>
                  <TableHead>Experience</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort('duration_minutes')}
                      className="inline-flex items-center gap-1 hover:text-text-primary transition-colors"
                    >
                      Duration <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort('questions')}
                      className="inline-flex items-center gap-1 hover:text-text-primary transition-colors"
                    >
                      Questions <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {paginated.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>
                      <div>
                        <p className="font-medium text-text-primary">{item.role || item.title}</p>
                        {item.title && item.role && (
                          <p className="text-xs text-text-muted mt-0.5 truncate max-w-xs">{item.title}</p>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="capitalize text-text-secondary">
                      {item.experience_level || '—'}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={item.status} />
                    </TableCell>
                    <TableCell className="tabular-nums text-text-secondary">
                      <span className="inline-flex items-center gap-1.5">
                        <Clock className="w-3.5 h-3.5 text-text-subtle" />
                        {item.duration_minutes ? `${item.duration_minutes} min` : '—'}
                      </span>
                    </TableCell>
                    <TableCell className="tabular-nums text-text-secondary">
                      <span className="inline-flex items-center gap-1.5">
                        <HelpCircle className="w-3.5 h-3.5 text-text-subtle" />
                        {Array.isArray(item.questions) ? item.questions.length : 0}
                      </span>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          {totalPages > 1 && (
            <div className="px-6 py-4 border-t border-border-default flex items-center justify-between gap-4">
              <p className="text-xs text-text-muted tabular-nums">
                Showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filtered.length)} of {filtered.length}
              </p>
              <Pagination currentPage={safePage} totalPages={totalPages} onPageChange={setPage} />
            </div>
          )}
        </Card>
      )}
    </div>
  )
}
