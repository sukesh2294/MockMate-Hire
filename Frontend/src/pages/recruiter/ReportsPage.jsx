import { useCallback, useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  RadialBarChart,
  RadialBar,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'
import {
  ArrowLeft,
  ThumbsUp,
  ThumbsDown,
  Medal,
  ShieldCheck,
  MessageSquareText,
  BarChart3,
} from 'lucide-react'
import {
  Card,
  CardTitle,
  Badge,
  StatusBadge,
  Button,
  PageHeader,
  EmptyState,
  LoadingScreen,
  ErrorState,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '../../components/ui'
import { ProgressBar } from '../../components/interview/ProgressBar'
import { interviewService } from '../../services/api/interviewService'
import { candidateService } from '../../services/api/candidateService'
import { getScoreColor, getScoreLabel } from '../../utils/scoreUtils'

const scoreDimensions = [
  { key: 'technical', label: 'Technical Knowledge' },
  { key: 'communication', label: 'Communication Clarity' },
  { key: 'confidence', label: 'Response Consistency' },
]

export default function ReportsPage() {
  const { candidateId } = useParams()
  const [report, setReport] = useState(null)
  const [ranking, setRanking] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  const handleRetry = useCallback(() => {
    setLoading(true)
    setError(null)
    setRefreshKey((k) => k + 1)
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([
      candidateService.getCandidateReport(candidateId),
      interviewService.getCandidateRanking(),
    ])
      .then(([r, rank]) => {
        if (!active) return
        setReport(r)
        setRanking(Array.isArray(rank) ? rank : [])
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Unable to load candidate report')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [candidateId, refreshKey])

  if (loading) return <LoadingScreen message="Loading candidate report..." />
  if (error) return <ErrorState title="Report unavailable" message={error} onRetry={handleRetry} />
  if (!report) return null

  const overallScore = report.overall_score ?? report.overallScore ?? 0
  const scoreHistory = Array.isArray(report.score_history ?? report.scoreHistory)
    ? report.score_history ?? report.scoreHistory
    : []
  const scores = report.scores || {}
  const suggestions = Array.isArray(report.suggestions) ? report.suggestions : []
  const strengths = Array.isArray(report.strengths) ? report.strengths : []
  const weaknesses = Array.isArray(report.weaknesses) ? report.weaknesses : []
  const radialData = [{ name: 'Score', value: overallScore, fill: 'var(--color-brand-primary)' }]

  return (
    <div className="space-y-6 lg:space-y-8">
      <PageHeader
        title={report.name}
        description={[report.role, report.interviewDate].filter(Boolean).join(' · ')}
        badge={<StatusBadge status={report.recommendation} />}
        actions={
          <Link to="/recruiter/candidates">
            <Button variant="outline" size="sm" icon={ArrowLeft}>
              Back to Candidates
            </Button>
          </Link>
        }
      />

      {/* Responsible AI & human review notice */}
      <div className="flex items-start gap-3 rounded-xl border border-brand-primary/20 bg-bg-brand/40 px-4 py-3 text-xs text-text-secondary">
        <ShieldCheck className="w-4 h-4 text-brand-primary shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          <strong className="font-semibold text-text-primary">Decision-support summary:</strong>{' '}
          Evaluation metrics are derived from job-relevant interview answers. Hiring teams retain final decision-making authority.
        </p>
      </div>

      {/* Overall Score & Dimension Breakdown */}
      <div className="grid lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-4 flex flex-col items-center justify-center text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-text-muted mb-2">
            Overall Score
          </p>
          <div className="relative w-44 h-44">
            <ResponsiveContainer width="100%" height="100%">
              <RadialBarChart
                cx="50%"
                cy="50%"
                innerRadius="72%"
                outerRadius="100%"
                data={radialData}
                startAngle={90}
                endAngle={-270}
              >
                <RadialBar background={{ fill: 'var(--color-bg-subtle)' }} dataKey="value" cornerRadius={8} />
              </RadialBarChart>
            </ResponsiveContainer>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-4xl font-bold tracking-tight text-text-primary tabular-nums">
                {overallScore}
              </span>
              <span className="text-xs text-text-muted">out of 100</span>
            </div>
          </div>
          <Badge variant={getScoreColor(overallScore) === 'success' ? 'success' : 'info'} className="mt-3">
            {getScoreLabel(overallScore)}
          </Badge>
        </Card>

        <Card className="lg:col-span-8 flex flex-col justify-center">
          <div className="mb-5">
            <CardTitle>Score Breakdown</CardTitle>
            <p className="text-xs text-text-muted mt-0.5">
              Component scores based on submitted interview responses
            </p>
          </div>
          <div className="space-y-5">
            {scoreDimensions.map((dim) => {
              const value = Number(scores[dim.key] ?? 0)
              return (
                <div key={dim.key}>
                  <div className="flex justify-between text-sm mb-1.5">
                    <span className="font-medium text-text-secondary">{dim.label}</span>
                    <span className="font-semibold text-text-primary tabular-nums">{value}/100</span>
                  </div>
                  <ProgressBar value={value} />
                </div>
              )
            })}
          </div>
        </Card>
      </div>

      {/* Strengths, Areas to Improve & Feedback */}
      <div className="grid md:grid-cols-3 gap-5">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
          <Card className="h-full">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-lg bg-success/10 text-success flex items-center justify-center">
                <ThumbsUp className="w-4 h-4" />
              </div>
              <CardTitle>Strengths</CardTitle>
            </div>
            {strengths.length === 0 ? (
              <p className="text-xs text-text-muted">No recorded strengths for this report.</p>
            ) : (
              <ul className="space-y-2.5">
                {strengths.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2 leading-relaxed">
                    <span className="text-success font-bold shrink-0">+</span>
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </motion.div>

        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 }}>
          <Card className="h-full">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-lg bg-danger/10 text-danger flex items-center justify-center">
                <ThumbsDown className="w-4 h-4" />
              </div>
              <CardTitle>Areas to Improve</CardTitle>
            </div>
            {weaknesses.length === 0 ? (
              <p className="text-xs text-text-muted">No improvement areas recorded.</p>
            ) : (
              <ul className="space-y-2.5">
                {weaknesses.map((w, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2 leading-relaxed">
                    <span className="text-danger font-bold shrink-0">–</span>
                    <span>{w}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </motion.div>

        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}>
          <Card className="h-full">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 rounded-lg bg-bg-brand text-brand-primary flex items-center justify-center">
                <MessageSquareText className="w-4 h-4" />
              </div>
              <CardTitle>Feedback &amp; Next Steps</CardTitle>
            </div>
            {suggestions.length === 0 ? (
              <p className="text-xs text-text-muted">No additional notes recorded.</p>
            ) : (
              <ul className="space-y-2.5">
                {suggestions.map((s, i) => (
                  <li key={i} className="text-sm text-text-secondary flex gap-2 leading-relaxed">
                    <span className="text-brand-primary font-bold shrink-0">•</span>
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </motion.div>
      </div>

      {/* Question-by-Question Chart */}
      <Card>
        <div className="mb-5">
          <CardTitle>Question-by-Question Performance</CardTitle>
          <p className="text-xs text-text-muted mt-0.5">Score distribution across evaluated prompts</p>
        </div>
        {scoreHistory.length === 0 ? (
          <EmptyState
            icon={BarChart3}
            title="No question-level breakdown available"
            description="Individual question scores will appear when structured answer evaluations are recorded."
            className="py-10"
          />
        ) : (
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={scoreHistory}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-default)" vertical={false} />
              <XAxis dataKey="question" tick={{ fontSize: 12, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: 'var(--color-text-muted)' }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  background: 'var(--color-bg-card)',
                  border: '1px solid var(--color-border-default)',
                  borderRadius: 10,
                  fontSize: 12,
                }}
              />
              <Bar dataKey="score" fill="var(--color-brand-primary)" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </Card>

      {/* Candidate Comparison Ranking */}
      <Card padding={false} className="overflow-hidden">
        <div className="px-6 py-4 border-b border-border-default flex items-center gap-2">
          <Medal className="w-4 h-4 text-warning" />
          <CardTitle>Candidate Ranking</CardTitle>
        </div>
        {ranking.length === 0 ? (
          <EmptyState
            icon={Medal}
            title="No comparison ranking available"
            description="Rankings update as more candidates complete their interviews."
            className="py-10"
          />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rank</TableHead>
                  <TableHead>Candidate</TableHead>
                  <TableHead className="text-right">Score</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {ranking.map((r) => (
                  <TableRow key={r.id} className={r.id === candidateId ? 'bg-bg-brand/35' : ''}>
                    <TableCell>
                      <span
                        className={`inline-flex w-6 h-6 rounded-full items-center justify-center text-xs font-bold tabular-nums ${
                          r.rank === 1
                            ? 'bg-warning/20 text-warning'
                            : 'bg-bg-subtle text-text-secondary'
                        }`}
                      >
                        {r.rank}
                      </span>
                    </TableCell>
                    <TableCell>
                      <Link
                        to={`/reports/${r.id}`}
                        className={`font-medium hover:text-brand-primary ${
                          r.id === candidateId ? 'text-brand-primary' : 'text-text-primary'
                        }`}
                      >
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
          </div>
        )}
      </Card>
    </div>
  )
}
