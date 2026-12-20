import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useUser } from '@clerk/clerk-react'
import { motion } from 'framer-motion'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
} from 'recharts'
import {
  Video,
  Users,
  TrendingUp,
  Star,
  Plus,
  Medal,
  CheckCircle2,
  Circle,
  ArrowRight,
  BarChart3,
} from 'lucide-react'
import {
  Card,
  CardTitle,
  Button,
  MetricCard,
  StatusBadge,
  EmptyState,
  ErrorState,
  SkeletonCard,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '../../components/ui'
import { interviewService } from '../../services/api/interviewService'

function getGreeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export default function DashboardPage() {
  const { user } = useUser()
  const [stats, setStats] = useState(null)
  const [activity, setActivity] = useState([])
  const [performance, setPerformance] = useState([])
  const [interviews, setInterviews] = useState([])
  const [candidates, setCandidates] = useState([])
  const [interviewCandidates, setInterviewCandidates] = useState([])
  const [ranking, setRanking] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  const handleRetry = () => {
    setLoading(true)
    setError(null)
    setRefreshKey((k) => k + 1)
  }

  useEffect(() => {
    let active = true
    Promise.all([
      interviewService.getDashboardStats(),
      interviewService.getInterviewActivity(),
      interviewService.getCandidatePerformance(),
      interviewService.getRecentInterviews(),
      interviewService.getRecentCandidates(),
      interviewService.getInterviewCandidates(),
      interviewService.getCandidateRanking(),
    ])
      .then(([s, a, p, i, c, ic, r]) => {
        if (!active) return
        setStats(s)
        setActivity(Array.isArray(a) ? a : [])
        setPerformance(Array.isArray(p) ? p : [])
        setInterviews(Array.isArray(i) ? i : [])
        setCandidates(Array.isArray(c) ? c : [])
        setInterviewCandidates(Array.isArray(ic) ? ic : [])
        setRanking(Array.isArray(r) ? r : [])
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed to load dashboard data')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const formattedDate = useMemo(
    () =>
      new Intl.DateTimeFormat('en-US', {
        weekday: 'long',
        month: 'long',
        day: 'numeric',
        year: 'numeric',
      }).format(new Date()),
    [],
  )

  const firstName = user?.firstName || user?.fullName?.split(' ')[0] || 'there'

  const onboardingSteps = useMemo(
    () => [
      {
        label: 'Create your first AI interview',
        done: (stats?.total_interviews ?? 0) > 0 || interviews.length > 0,
        to: '/recruiter/create-interview',
        cta: 'Create',
      },
      {
        label: 'Screen at least one candidate',
        done: (stats?.candidates_screened ?? 0) > 0 || candidates.length > 0,
        to: '/recruiter/candidates',
        cta: 'View',
      },
      {
        label: 'Review a completed evaluation report',
        done: interviewCandidates.some((c) => c.status === 'completed') || ranking.length > 0,
        to: '/recruiter/candidates',
        cta: 'Reports',
      },
    ],
    [stats, interviews.length, candidates.length, interviewCandidates, ranking.length],
  )

  const completedSteps = onboardingSteps.filter((s) => s.done).length
  const showOnboarding = completedSteps < onboardingSteps.length

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-16 w-72 rounded-xl bg-bg-subtle animate-pulse" />
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
        <div className="grid lg:grid-cols-2 gap-6">
          <SkeletonCard />
          <SkeletonCard />
        </div>
      </div>
    )
  }

  if (error) {
    return <ErrorState title="Dashboard unavailable" message={error} onRetry={handleRetry} />
  }

  const totalInterviews = stats?.total_interviews ?? 0
  const candidatesScreened = stats?.candidates_screened ?? 0
  const averageScore = stats?.average_score ?? 0
  const recommendedCount = stats?.recommended_candidates ?? 0

  return (
    <div className="space-y-6 lg:space-y-8">
      {/* Welcome header & quick actions */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22 }}
        className="flex flex-col lg:flex-row lg:items-end justify-between gap-4"
      >
        <div>
          <p className="text-xs font-medium text-text-muted uppercase tracking-wider mb-1">
            {formattedDate}
          </p>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-text-primary">
            {getGreeting()}, {firstName}
          </h1>
          <p className="text-sm text-text-tertiary mt-1">
            Here is what is happening across your recruitment pipeline.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link to="/recruiter/candidates">
            <Button variant="outline" size="sm" icon={Users}>
              Candidates
            </Button>
          </Link>
          <Link to="/recruiter/interviews">
            <Button variant="secondary" size="sm" icon={Video}>
              Interviews
            </Button>
          </Link>
          <Link to="/recruiter/create-interview">
            <Button size="sm" icon={Plus}>
              Create Interview
            </Button>
          </Link>
        </div>
      </motion.div>

      {/* KPI Metrics (strictly backend data, no fabricated trends) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Total Interviews"
          value={totalInterviews}
          icon={Video}
          description="Configured AI screening sessions"
        />
        <MetricCard
          label="Candidates Screened"
          value={candidatesScreened}
          icon={Users}
          description="Applicants recorded in pipeline"
        />
        <MetricCard
          label="Average Score"
          value={candidatesScreened > 0 ? `${averageScore}%` : '—'}
          icon={TrendingUp}
          description={candidatesScreened > 0 ? 'Mean evaluation score' : 'No completed scores yet'}
        />
        <MetricCard
          label="Recommended"
          value={recommendedCount}
          icon={Star}
          description="Candidates flagged for human review"
        />
      </div>

      {/* Onboarding checklist based on real account state */}
      {showOnboarding && (
        <Card className="bg-gradient-to-r from-bg-brand/60 via-bg-card to-bg-card border-brand-primary/20">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
            <div>
              <CardTitle>Getting started checklist</CardTitle>
              <p className="text-xs text-text-muted mt-0.5">
                {completedSteps} of {onboardingSteps.length} steps completed based on your workspace data
              </p>
            </div>
            <div className="w-full sm:w-40 h-2 rounded-full bg-bg-subtle overflow-hidden">
              <div
                className="h-full rounded-full bg-brand-primary transition-all duration-300"
                style={{ width: `${(completedSteps / onboardingSteps.length) * 100}%` }}
              />
            </div>
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            {onboardingSteps.map((step) => (
              <div
                key={step.label}
                className="flex items-center justify-between gap-3 rounded-lg border border-border-default bg-bg-card px-3.5 py-2.5"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {step.done ? (
                    <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                  ) : (
                    <Circle className="w-4 h-4 text-text-subtle shrink-0" />
                  )}
                  <span
                    className={`text-xs font-medium truncate ${
                      step.done ? 'text-text-muted line-through' : 'text-text-primary'
                    }`}
                  >
                    {step.label}
                  </span>
                </div>
                {!step.done && (
                  <Link
                    to={step.to}
                    className="text-xs font-semibold text-brand-primary hover:underline shrink-0"
                  >
                    {step.cta}
                  </Link>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <Card>
          <div className="flex items-center justify-between mb-5">
            <div>
              <CardTitle>Interview Activity</CardTitle>
              <p className="text-xs text-text-muted mt-0.5">Scheduled vs. completed interviews</p>
            </div>
          </div>
          {activity.length === 0 ? (
            <EmptyState
              icon={BarChart3}
              title="No activity yet"
              description="Activity metrics will appear once interviews are scheduled and completed."
              className="py-10"
            />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={activity}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-default)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 12, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 12, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    background: 'var(--color-bg-card)',
                    border: '1px solid var(--color-border-default)',
                    borderRadius: 10,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="interviews" fill="var(--color-brand-primary)" radius={[6, 6, 0, 0]} name="Scheduled" />
                <Bar dataKey="completed" fill="var(--color-brand-tint)" radius={[6, 6, 0, 0]} name="Completed" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-5">
            <div>
              <CardTitle>Candidate Performance</CardTitle>
              <p className="text-xs text-text-muted mt-0.5">Average evaluation scores by category</p>
            </div>
          </div>
          {performance.length === 0 ? (
            <EmptyState
              icon={TrendingUp}
              title="No performance data yet"
              description="Category scores populate automatically after candidate interviews are evaluated."
              className="py-10"
            />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-default)" vertical={false} />
                <XAxis dataKey="category" tick={{ fontSize: 11, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    background: 'var(--color-bg-card)',
                    border: '1px solid var(--color-border-default)',
                    borderRadius: 10,
                    fontSize: 12,
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="score"
                  stroke="var(--color-brand-primary)"
                  strokeWidth={2.5}
                  dot={{ fill: 'var(--color-brand-primary)', r: 4 }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>

      {/* Candidate Status & Ranking */}
      <div className="grid lg:grid-cols-2 gap-6">
        <Card padding={false} className="overflow-hidden">
          <div className="px-6 py-4 border-b border-border-default flex items-center justify-between">
            <CardTitle>Candidate Pipeline</CardTitle>
            <Link to="/recruiter/candidates" className="text-xs font-medium text-brand-primary hover:underline inline-flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {interviewCandidates.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No candidates in pipeline"
              description="Share an interview link to begin screening candidates."
              className="py-10"
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Candidate</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {interviewCandidates.slice(0, 6).map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="font-medium text-text-primary">{c.name}</TableCell>
                    <TableCell><StatusBadge status={c.status} /></TableCell>
                    <TableCell className="text-right">
                      {c.status === 'completed' ? (
                        <Link to={`/reports/${c.id}`}>
                          <Button size="sm" variant="ghost">View Report</Button>
                        </Link>
                      ) : (
                        <span className="text-xs text-text-subtle">Awaiting interview</span>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Card>

        <Card padding={false} className="overflow-hidden">
          <div className="px-6 py-4 border-b border-border-default flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Medal className="w-4 h-4 text-warning" />
              <CardTitle>Top Evaluations</CardTitle>
            </div>
            <span className="text-xs text-text-muted">Human review required</span>
          </div>
          {ranking.length === 0 ? (
            <EmptyState
              icon={Medal}
              title="No evaluations yet"
              description="Completed interview reports will be summarized here."
              className="py-10"
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rank</TableHead>
                  <TableHead>Candidate</TableHead>
                  <TableHead className="text-right">Score</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {ranking.slice(0, 6).map((r) => (
                  <TableRow key={r.id}>
                    <TableCell>
                      <span
                        className={`inline-flex w-6 h-6 rounded-full items-center justify-center text-xs font-bold tabular-nums ${
                          r.rank === 1
                            ? 'bg-warning/20 text-warning'
                            : r.rank === 2
                              ? 'bg-bg-subtle text-text-secondary'
                              : 'bg-bg-brand text-brand-primary'
                        }`}
                      >
                        {r.rank}
                      </span>
                    </TableCell>
                    <TableCell>
                      <Link to={`/reports/${r.id}`} className="font-medium text-text-primary hover:text-brand-primary">
                        {r.name}
                      </Link>
                    </TableCell>
                    <TableCell className="text-right font-semibold tabular-nums text-success">
                      {r.score}%
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Card>
      </div>

      {/* Recent Interviews & Recent Candidates */}
      <div className="grid lg:grid-cols-2 gap-6">
        <Card padding={false} className="overflow-hidden">
          <div className="px-6 py-4 border-b border-border-default flex items-center justify-between">
            <CardTitle>Recent Interviews</CardTitle>
            <Link to="/recruiter/interviews" className="text-xs font-medium text-brand-primary hover:underline inline-flex items-center gap-1">
              Manage <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {interviews.length === 0 ? (
            <EmptyState
              icon={Video}
              title="No interviews created"
              description="Create your first AI interview to start screening."
              className="py-10"
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Role</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Avg Score</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {interviews.slice(0, 5).map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-medium text-text-primary">{item.role || item.title}</TableCell>
                    <TableCell><StatusBadge status={item.status} /></TableCell>
                    <TableCell className="text-right tabular-nums">
                      {item.avgScore ? `${item.avgScore}%` : '—'}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Card>

        <Card padding={false} className="overflow-hidden">
          <div className="px-6 py-4 border-b border-border-default flex items-center justify-between">
            <CardTitle>Recent Candidates</CardTitle>
            <Link to="/recruiter/candidates" className="text-xs font-medium text-brand-primary hover:underline inline-flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {candidates.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No candidates yet"
              description="Candidates who complete interviews will appear here."
              className="py-10"
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Score</TableHead>
                  <TableHead className="text-right">Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {candidates.slice(0, 5).map((c) => (
                  <TableRow key={c.id}>
                    <TableCell>
                      <Link to={`/reports/${c.id}`} className="font-medium text-text-primary hover:text-brand-primary">
                        {c.name}
                      </Link>
                    </TableCell>
                    <TableCell className="tabular-nums">{c.score != null ? `${c.score}%` : '—'}</TableCell>
                    <TableCell className="text-right"><StatusBadge status={c.status} /></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Card>
      </div>
    </div>
  )
}
