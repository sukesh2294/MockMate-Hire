import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Copy,
  Check,
  Link as LinkIcon,
  Sparkles,
  Database,
  ArrowLeft,
  ArrowRight,
  Clock,
  HelpCircle,
} from 'lucide-react'
import {
  Button,
  Input,
  Select,
  Card,
  CardTitle,
  CardDescription,
  Badge,
  PageHeader,
} from '../../components/ui'
import { useToast } from '../../hooks/useToast'
import { interviewService } from '../../services/api/interviewService'

const experienceOptions = [
  { value: 'fresher', label: 'Fresher (0-1 years)' },
  { value: 'entry', label: 'Entry Level (0-2 years)' },
  { value: 'mid', label: 'Mid Level (3-5 years)' },
  { value: 'senior', label: 'Senior (6-10 years)' },
  { value: 'lead', label: 'Lead / Principal (10+ years)' },
]

const durationOptions = [
  { value: '10', label: '10 minutes' },
  { value: '15', label: '15 minutes' },
  { value: '30', label: '30 minutes' },
  { value: '45', label: '45 minutes' },
  { value: '60', label: '60 minutes' },
]

const STEPS = [
  { title: 'Configure', subtitle: 'Role & duration' },
  { title: 'Review Questions', subtitle: 'AI question plan' },
  { title: 'Share Link', subtitle: 'Invite candidates' },
]

export default function CreateInterviewPage() {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({
    defaultValues: {
      jobRole: 'Frontend Developer',
      experienceLevel: 'fresher',
      duration: '10',
      questionCount: '5',
    },
  })
  const { addToast } = useToast()
  const [step, setStep] = useState(0)
  const [generating, setGenerating] = useState(false)
  const [questions, setQuestions] = useState(null)
  const [generated, setGenerated] = useState(null)
  const [copied, setCopied] = useState(false)

  const onGenerateInterview = async (data) => {
    setGenerating(true)
    try {
      const payload = {
        title: `${data.jobRole} AI Screening`,
        role: data.jobRole,
        experience_level: data.experienceLevel,
        duration_minutes: Number(data.duration),
        question_count: Number(data.questionCount),
      }
      const result = await interviewService.createInterview(payload)
      setQuestions(result.questions || [])
      setGenerated(result)
      setStep(1)
      addToast('Interview created and AI questions generated!', 'success')
    } catch (error) {
      addToast(error.message || 'Failed to create interview', 'error')
    } finally {
      setGenerating(false)
    }
  }

  const copyLink = () => {
    if (!generated) return
    const link = `${window.location.origin}/candidate/${generated.id}`
    navigator.clipboard.writeText(link)
    setCopied(true)
    addToast('Interview link copied to clipboard', 'success')
    setTimeout(() => setCopied(false), 2000)
  }

  const candidateLink = generated ? `${window.location.origin}/candidate/${generated.id}` : ''

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <PageHeader
        title="Create Interview"
        description="Configure a structured AI screening interview and generate a shareable candidate link."
        actions={
          <Link to="/recruiter/interviews">
            <Button variant="ghost" size="sm" icon={ArrowLeft}>
              All Interviews
            </Button>
          </Link>
        }
      />

      {/* Stepper */}
      <nav aria-label="Interview creation progress" className="grid grid-cols-3 gap-2 sm:gap-3">
        {STEPS.map((item, i) => {
          const isActive = i === step
          const isDone = i < step
          return (
            <div
              key={item.title}
              className={`flex items-center gap-3 rounded-xl border px-3.5 py-3 transition-colors ${
                isActive
                  ? 'border-brand-primary bg-bg-brand/60'
                  : isDone
                    ? 'border-success/30 bg-success/5'
                    : 'border-border-default bg-bg-card'
              }`}
            >
              <span
                className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                  isActive
                    ? 'bg-brand-primary text-white'
                    : isDone
                      ? 'bg-success text-white'
                      : 'bg-bg-subtle text-text-muted'
                }`}
              >
                {isDone ? <Check className="w-3.5 h-3.5" /> : i + 1}
              </span>
              <div className="min-w-0 hidden sm:block">
                <p className={`text-xs font-semibold truncate ${isActive ? 'text-brand-primary' : 'text-text-primary'}`}>
                  {item.title}
                </p>
                <p className="text-[11px] text-text-muted truncate">{item.subtitle}</p>
              </div>
            </div>
          )
        })}
      </nav>

      <AnimatePresence mode="wait">
        {step === 0 && (
          <motion.div
            key="form"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.18 }}
          >
            <Card>
              <div className="mb-6">
                <CardTitle>Role Configuration</CardTitle>
                <CardDescription>
                  Specify the target role, experience level, duration, and question count.
                </CardDescription>
              </div>

              <form onSubmit={handleSubmit(onGenerateInterview)} className="space-y-5">
                <Input
                  label="Job Role"
                  placeholder="e.g. Senior Backend Engineer"
                  error={errors.jobRole?.message}
                  {...register('jobRole', { required: 'Job role is required' })}
                />

                <Select
                  label="Experience Level"
                  options={experienceOptions}
                  placeholder="Select experience level"
                  error={errors.experienceLevel?.message}
                  {...register('experienceLevel', { required: 'Experience level is required' })}
                />

                <div className="grid sm:grid-cols-2 gap-4">
                  <Select
                    label="Interview Duration"
                    options={durationOptions}
                    placeholder="Select duration"
                    error={errors.duration?.message}
                    {...register('duration', { required: 'Duration is required' })}
                  />
                  <Input
                    label="Number of Questions"
                    type="number"
                    min={3}
                    max={20}
                    placeholder="5"
                    error={errors.questionCount?.message}
                    {...register('questionCount', {
                      required: 'Required',
                      min: { value: 3, message: 'Minimum 3 questions' },
                      max: { value: 20, message: 'Maximum 20 questions' },
                    })}
                  />
                </div>

                <div className="pt-2 flex justify-end">
                  <Button type="submit" loading={generating} icon={Sparkles}>
                    Generate Interview
                  </Button>
                </div>
              </form>
            </Card>
          </motion.div>
        )}

        {step === 1 && questions && (
          <motion.div
            key="questions"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.18 }}
            className="space-y-4"
          >
            <Card>
              <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
                <div>
                  <CardTitle>AI Question Plan</CardTitle>
                  <CardDescription>
                    {questions.length} structured questions saved for {generated?.role || 'this role'}
                  </CardDescription>
                </div>
                <Badge variant="success" className="inline-flex items-center gap-1">
                  <Database className="w-3 h-3" /> Saved
                </Badge>
              </div>

              <ol className="space-y-3">
                {questions.map((q, i) => (
                  <motion.li
                    key={q.id || i}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: Math.min(i * 0.05, 0.25) }}
                    className="flex gap-3 p-3.5 rounded-xl bg-bg-base/70 border border-border-default"
                  >
                    <span className="w-6 h-6 rounded-full bg-brand-primary text-white text-xs flex items-center justify-center shrink-0 font-semibold tabular-nums">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm text-text-primary leading-relaxed">{q.text}</p>
                      {q.type && (
                        <Badge variant="default" className="mt-2 capitalize">
                          {q.type.replace(/_/g, ' ')}
                        </Badge>
                      )}
                    </div>
                  </motion.li>
                ))}
              </ol>

              <div className="mt-6 pt-5 border-t border-border-default flex items-center justify-between gap-3">
                <Button variant="outline" onClick={() => setStep(0)} icon={ArrowLeft}>
                  Back
                </Button>
                <Button onClick={() => setStep(2)} icon={ArrowRight}>
                  Continue to Share Link
                </Button>
              </div>
            </Card>
          </motion.div>
        )}

        {step === 2 && generated && (
          <motion.div
            key="link"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.18 }}
          >
            <Card className="border-brand-primary/25">
              <div className="flex flex-wrap items-start justify-between gap-3 mb-6">
                <div>
                  <CardTitle>Interview Link Ready</CardTitle>
                  <CardDescription>
                    Share this link with candidates to begin their screening interview.
                  </CardDescription>
                </div>
                <Badge variant="success">Active</Badge>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
                <div className="rounded-lg border border-border-default bg-bg-base/60 p-3">
                  <p className="text-[11px] text-text-muted uppercase tracking-wide">Role</p>
                  <p className="text-sm font-semibold text-text-primary mt-0.5 truncate">{generated.role}</p>
                </div>
                <div className="rounded-lg border border-border-default bg-bg-base/60 p-3">
                  <p className="text-[11px] text-text-muted uppercase tracking-wide">Level</p>
                  <p className="text-sm font-semibold text-text-primary mt-0.5 capitalize">{generated.experience_level}</p>
                </div>
                <div className="rounded-lg border border-border-default bg-bg-base/60 p-3">
                  <p className="text-[11px] text-text-muted uppercase tracking-wide flex items-center gap-1">
                    <Clock className="w-3 h-3" /> Duration
                  </p>
                  <p className="text-sm font-semibold text-text-primary mt-0.5 tabular-nums">{generated.duration_minutes} min</p>
                </div>
                <div className="rounded-lg border border-border-default bg-bg-base/60 p-3">
                  <p className="text-[11px] text-text-muted uppercase tracking-wide flex items-center gap-1">
                    <HelpCircle className="w-3 h-3" /> Questions
                  </p>
                  <p className="text-sm font-semibold text-text-primary mt-0.5 tabular-nums">{generated.questions?.length || 0}</p>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 p-3 bg-bg-subtle rounded-xl border border-border-default">
                <div className="flex items-center gap-2 min-w-0 flex-1">
                  <LinkIcon className="w-4 h-4 text-text-muted shrink-0" />
                  <code className="text-xs sm:text-sm text-brand-primary font-medium truncate">
                    {candidateLink}
                  </code>
                </div>
                <Button size="sm" onClick={copyLink} icon={copied ? Check : Copy} className="shrink-0">
                  {copied ? 'Copied' : 'Copy Link'}
                </Button>
              </div>

              <div className="mt-6 pt-5 border-t border-border-default flex flex-wrap items-center justify-between gap-3">
                <Button
                  variant="ghost"
                  onClick={() => {
                    setStep(0)
                    setGenerated(null)
                    setQuestions(null)
                  }}
                >
                  Create Another
                </Button>
                <Link to="/recruiter/interviews">
                  <Button variant="secondary">Go to Interviews</Button>
                </Link>
              </div>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
