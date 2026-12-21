import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useUser } from '@clerk/clerk-react'
import { motion } from 'framer-motion'
import {
  Calendar,
  Clock,
  Play,
  CheckCircle2,
  Circle,
  FileText,
  Sparkles,
  Upload,
  ArrowRight,
  Video,
} from 'lucide-react'
import {
  Card,
  CardTitle,
  Button,
  Badge,
  MetricCard,
  StatusBadge,
  SkeletonCard,
  ErrorState,
  EmptyState,
} from '../../components/ui'
import { interviewService } from '../../services/api/interviewService'
import { candidateService } from '../../services/api/candidateService'
import { practiceService } from '../../services/api/practiceService'

export default function CandidateDashboardPage() {
  const { user } = useUser()
  const navigate = useNavigate()
  const [interviews, setInterviews] = useState([])
  const [resumeVersions, setResumeVersions] = useState([])
  const [resumeLoaded, setResumeLoaded] = useState(false)
  const [hasPracticeHistory, setHasPracticeHistory] = useState(false)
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
      interviewService.getInterviews(),
      candidateService
        .getResumeVersions()
        .then((res) => (Array.isArray(res) ? res : res?.versions || []))
        .catch(() => null),
      practiceService
        .getPracticeHistory()
        .then((res) => (Array.isArray(res) ? res : []))
        .catch(() => null),
    ])
      .then(([interviewData, versionData, practiceData]) => {
        if (!active) return
        setInterviews(Array.isArray(interviewData) ? interviewData : [])
        if (versionData !== null) {
          setResumeVersions(versionData)
          setResumeLoaded(true)
        } else {
          setResumeLoaded(false)
        }
        if (practiceData !== null) {
          setHasPracticeHistory(practiceData.length > 0)
        }
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Unable to load available interviews')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const firstName = user?.firstName || user?.fullName?.split(' ')[0] || 'Candidate'
  const activeResume = useMemo(
    () => resumeVersions.find((v) => v.is_active) || resumeVersions[0] || null,
    [resumeVersions],
  )

  const upcomingInterviews = interviews.filter((i) => i.status !== 'completed')
  const completedInterviews = interviews.filter((i) => i.status === 'completed')

  const checklist = [
    {
      label: 'Upload your latest PDF resume',
      done: Boolean(activeResume),
      to: '/candidate/resume',
      cta: 'Upload',
    },
    {
      label: 'Try a practice interview session',
      done: hasPracticeHistory,
      optional: true,
      to: '/candidate/practice',
      cta: 'Practice',
    },
    {
      label: 'Complete an assigned interview',
      done: completedInterviews.length > 0,
      to: upcomingInterviews[0] ? `/candidate/${upcomingInterviews[0].id}` : null,
      cta: 'Start',
    },
  ]

  return (
    <div className="space-y-6 lg:space-y-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col sm:flex-row sm:items-end justify-between gap-4"
      >
        <div>
          <Badge variant="primary" className="mb-2.5">Candidate Portal</Badge>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-text-primary">
            Welcome back, {firstName}
          </h1>
          <p className="text-sm text-text-tertiary mt-1">
            Track your interviews, keep your resume ready, and sharpen your skills in Practice Mode.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/candidate/resume">
            <Button variant="outline" size="sm" icon={FileText}>
              My Resume
            </Button>
          </Link>
          <Link to="/candidate/practice">
            <Button size="sm" icon={Sparkles}>
              Practice Interview
            </Button>
          </Link>
        </div>
      </motion.div>

      {/* Summary metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          label="Open Interviews"
          value={loading ? '—' : upcomingInterviews.length}
          icon={Calendar}
          description="Ready to attend"
        />
        <MetricCard
          label="Completed"
          value={loading ? '—' : completedInterviews.length}
          icon={CheckCircle2}
          description="Submitted interview sessions"
        />
        <MetricCard
          label="Resume Status"
          value={
            !resumeLoaded
              ? 'Manage'
              : activeResume
                ? `v${activeResume.version_number ?? 1} Active`
                : 'Not uploaded'
          }
          icon={FileText}
          description={
            activeResume?.original_filename
              ? activeResume.original_filename
              : 'Upload a PDF resume for interviews'
          }
        />
      </div>

      {/* Checklist + Practice Hub */}
      <div className="grid lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5">
          <CardTitle className="mb-1">Preparation Checklist</CardTitle>
          <p className="text-xs text-text-muted mb-4">
            Real-time status based on your account data
          </p>
          <ul className="space-y-2.5">
            {checklist.map((item) => (
              <li
                key={item.label}
                className="flex items-center justify-between gap-3 rounded-lg border border-border-default bg-bg-base/60 px-3 py-2.5"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {item.done ? (
                    <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                  ) : (
                    <Circle className="w-4 h-4 text-text-subtle shrink-0" />
                  )}
                  <span className={`text-xs font-medium truncate ${item.done ? 'text-text-muted line-through' : 'text-text-primary'}`}>
                    {item.label}
                  </span>
                </div>
                {!item.done && item.to && (
                  <Link
                    to={item.to}
                    className="text-xs font-semibold text-brand-primary hover:underline shrink-0"
                  >
                    {item.cta}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </Card>

        <Card className="lg:col-span-7 flex flex-col justify-between bg-gradient-to-br from-brand-primary/[0.08] via-bg-card to-bg-card border-brand-primary/20">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-primary">
              <Sparkles className="w-3.5 h-3.5" />
              AI Practice &amp; Mock Hub
            </div>
            <h2 className="text-xl font-bold text-text-primary">
              Practice before your live interview
            </h2>
            <p className="text-sm text-text-tertiary max-w-xl leading-relaxed">
              Rehearse technical, system design, frontend, or behavioral questions and receive structured feedback on your answers, plus quizzes and flashcards.
            </p>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Link to="/candidate/practice">
              <Button icon={Play}>Start Mock Practice</Button>
            </Link>
            <Link to="/candidate/resume">
              <Button variant="ghost" icon={Upload}>
                {activeResume ? 'Manage Resume Versions' : 'Upload Resume'}
              </Button>
            </Link>
          </div>
        </Card>
      </div>

      {/* Interview List */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-text-primary">Your Interviews</h2>
          <span className="text-xs text-text-muted tabular-nums">
            {interviews.length} total
          </span>
        </div>

        {loading ? (
          <div className="space-y-3">
            <SkeletonCard />
            <SkeletonCard />
          </div>
        ) : error ? (
          <ErrorState title="Could not load interviews" message={error} onRetry={handleRetry} />
        ) : interviews.length === 0 ? (
          <EmptyState
            icon={Video}
            title="No interviews assigned yet"
            description="When a recruiter invites you to an AI interview, it will appear here. Try Practice Mode in the meantime."
            actionLabel="Open Practice Mode"
            action={() => navigate('/candidate/practice')}
          />
        ) : (
          <div className="grid gap-3">
            {interviews.map((interview, index) => {
              const canStart = interview.status !== 'completed'
              return (
                <motion.div
                  key={interview.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(index * 0.04, 0.2) }}
                >
                  <Card hover className="flex flex-col sm:flex-row sm:items-center gap-4 sm:justify-between">
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <CardTitle className="truncate">{interview.role || interview.title}</CardTitle>
                        <StatusBadge status={interview.status} />
                      </div>
                      {interview.title && interview.role && (
                        <p className="text-sm text-text-muted truncate">{interview.title}</p>
                      )}
                      <div className="flex flex-wrap gap-4 text-xs text-text-tertiary">
                        <span className="inline-flex items-center gap-1 capitalize">
                          <Calendar className="w-3.5 h-3.5" />
                          {interview.experience_level || 'Standard'}
                        </span>
                        <span className="inline-flex items-center gap-1 tabular-nums">
                          <Clock className="w-3.5 h-3.5" />
                          {interview.duration_minutes ? `${interview.duration_minutes} min` : '30 min'}
                        </span>
                      </div>
                    </div>

                    <div className="shrink-0">
                      {canStart ? (
                        <Link to={`/candidate/${interview.id}`}>
                          <Button icon={Play} size="sm">
                            Start Interview
                          </Button>
                        </Link>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-success">
                          Completed <ArrowRight className="w-3.5 h-3.5" />
                        </span>
                      )}
                    </div>
                  </Card>
                </motion.div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
