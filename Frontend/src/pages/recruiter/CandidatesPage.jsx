import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpDown, FileBarChart2, Users } from 'lucide-react'
import {
  Card,
  PageHeader,
  SearchInput,
  StatusBadge,
  Avatar,
  Button,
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
import { candidateService } from '../../services/api/candidateService'

const PAGE_SIZE = 10

export default function CandidatesPage() {
  const [candidates, setCandidates] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [sortBy, setSortBy] = useState('score')
  const [sortDir, setSortDir] = useState('desc')
  const [page, setPage] = useState(1)
  const [refreshKey, setRefreshKey] = useState(0)

  const handleRetry = useCallback(() => {
    setLoading(true)
    setError(null)
    setRefreshKey((k) => k + 1)
  }, [])

  useEffect(() => {
    let active = true
    candidateService
      .getCandidates()
      .then((data) => {
        if (active) setCandidates(Array.isArray(data) ? data : [])
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed to load candidates')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const statuses = useMemo(() => {
    const set = new Set()
    candidates.forEach((c) => {
      if (c.status) set.add(c.status.toLowerCase())
    })
    return ['all', ...Array.from(set)]
  }, [candidates])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return candidates
      .filter((c) => {
        if (statusFilter !== 'all' && (c.status || '').toLowerCase() !== statusFilter) {
          return false
        }
        if (!q) return true
        return (
          c.name?.toLowerCase().includes(q) ||
          c.email?.toLowerCase().includes(q) ||
          c.role?.toLowerCase().includes(q)
        )
      })
      .sort((a, b) => {
        const av = a[sortBy]
        const bv = b[sortBy]
        if (sortBy === 'score') {
          return sortDir === 'asc' ? (Number(av) || 0) - (Number(bv) || 0) : (Number(bv) || 0) - (Number(av) || 0)
        }
        return sortDir === 'asc'
          ? String(av || '').localeCompare(String(bv || ''))
          : String(bv || '').localeCompare(String(av || ''))
      })
  }, [candidates, search, statusFilter, sortBy, sortDir])

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const paginated = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  const toggleSort = (key) => {
    if (sortBy === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(key)
      setSortDir(key === 'score' ? 'desc' : 'asc')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Candidates"
        description="Review screened candidates, filter by status, and open structured evaluation reports."
      />

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-1.5">
          {statuses.map((st) => {
            const active = statusFilter === st
            return (
              <button
                key={st}
                type="button"
                onClick={() => {
                  setStatusFilter(st)
                  setPage(1)
                }}
                className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors capitalize ${
                  active
                    ? 'border-brand-primary bg-bg-brand text-brand-primary'
                    : 'border-border-default bg-bg-card text-text-muted hover:text-text-primary'
                }`}
              >
                {st === 'all' ? 'All statuses' : st.replace(/_/g, ' ')}
              </button>
            )
          })}
        </div>

        <SearchInput
          placeholder="Search name, email, or role…"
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
        <ErrorState title="Could not load candidates" message={error} onRetry={handleRetry} />
      ) : filtered.length === 0 ? (
        <Card>
          <EmptyState
            icon={Users}
            title={search || statusFilter !== 'all' ? 'No matching candidates' : 'No candidates screened yet'}
            description={
              search || statusFilter !== 'all'
                ? 'Adjust your search query or status filter to see more candidates.'
                : 'Share an interview link with applicants to see their results here.'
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
                      onClick={() => toggleSort('name')}
                      className="inline-flex items-center gap-1 hover:text-text-primary transition-colors"
                    >
                      Candidate <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </TableHead>
                  <TableHead>Role</TableHead>
                  <TableHead>
                    <button
                      type="button"
                      onClick={() => toggleSort('score')}
                      className="inline-flex items-center gap-1 hover:text-text-primary transition-colors"
                    >
                      Score <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead className="text-right">Report</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {paginated.map((c) => {
                  const numericScore = Number(c.score)
                  const scoreColor = Number.isNaN(numericScore)
                    ? 'text-text-muted'
                    : numericScore >= 75
                      ? 'text-success'
                      : numericScore >= 60
                        ? 'text-warning'
                        : 'text-danger'
                  return (
                    <TableRow key={c.id}>
                      <TableCell>
                        <Link to={`/reports/${c.id}`} className="flex items-center gap-3 group">
                          <Avatar name={c.name} size="sm" />
                          <div className="min-w-0">
                            <p className="font-medium text-text-primary group-hover:text-brand-primary transition-colors truncate">
                              {c.name}
                            </p>
                            {c.email && (
                              <p className="text-xs text-text-muted truncate">{c.email}</p>
                            )}
                          </div>
                        </Link>
                      </TableCell>
                      <TableCell className="text-text-secondary">{c.role || '—'}</TableCell>
                      <TableCell className={`font-semibold tabular-nums ${scoreColor}`}>
                        {c.score != null ? `${c.score}%` : '—'}
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={c.status} />
                      </TableCell>
                      <TableCell className="text-text-muted tabular-nums">
                        {c.date || '—'}
                      </TableCell>
                      <TableCell className="text-right">
                        <Link to={`/reports/${c.id}`}>
                          <Button size="sm" variant="ghost" icon={FileBarChart2}>
                            Report
                          </Button>
                        </Link>
                      </TableCell>
                    </TableRow>
                  )
                })}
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
