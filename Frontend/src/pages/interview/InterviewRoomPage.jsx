import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Mic,
  MicOff,
  SkipForward,
  AlertCircle,
  Monitor,
  MonitorOff,
  VideoOff,
  PhoneOff,
  CheckCircle2,
} from 'lucide-react'
import { Button, Badge, LoadingScreen, ConfirmationDialog } from '../../components/ui'
import { BrandMark } from '../../components/brand/BrandLogo'
import { QuestionCard } from '../../components/interview/QuestionCard'
import { TranscriptBox } from '../../components/interview/TranscriptBox'
import { ProgressBar } from '../../components/interview/ProgressBar'
import { Timer } from '../../components/interview/Timer'
import { useInterviewTimer } from '../../hooks/useInterviewTimer'
import { interviewService } from '../../services/api/interviewService'
import { livekitService } from '../../services/livekit/livekitService'
import { AvatarProvider } from '../../components/avatar/AvatarProvider'
import { AvatarContainer } from '../../components/avatar/AvatarContainer'
import { AvatarStateManager } from '../../components/avatar/AvatarStateManager'

import {
  LiveKitRoom,
  RoomAudioRenderer,
  VideoTrack,
  useRoomContext,
  useLocalParticipant,
  useTracks,
} from '@livekit/components-react'
import { Track } from 'livekit-client'

const PHASES = {
  ASKING: 'asking',
  COMPLETE: 'complete',
}

function VoiceStatus({ status }) {
  const configs = {
    idle: { label: 'Ready', dot: 'bg-text-subtle' },
    listening: { label: 'Listening', dot: 'bg-success animate-pulse' },
    speaking: { label: 'AI Speaking', dot: 'bg-brand-primary animate-pulse' },
    thinking: { label: 'Thinking', dot: 'bg-accent-sky animate-pulse' },
  }
  const current = configs[status] || configs.idle
  return (
    <div className="inline-flex items-center gap-2 rounded-full border border-border-default bg-bg-subtle px-3 py-1">
      <span className={`w-2 h-2 rounded-full ${current.dot}`} />
      <span className="text-xs font-medium text-text-secondary">{current.label}</span>
    </div>
  )
}

function InterviewRoomContent({ interviewId }) {
  const navigate = useNavigate()
  const [phase, setPhase] = useState(PHASES.ASKING)
  const [interview, setInterview] = useState(null)
  const [questions, setQuestions] = useState([])
  const [currentIndex, setCurrentIndex] = useState(0)
  const [transcript, setTranscript] = useState([])
  const [voiceStatus, setVoiceStatus] = useState('idle')
  const [loadError, setLoadError] = useState(null)
  const [cameraError, setCameraError] = useState(false)
  const [endDialogOpen, setEndDialogOpen] = useState(false)

  const [resumeAnalysis] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem('resumeAnalysis') || 'null')
    } catch {
      return null
    }
  })

  const videoRef = useRef(null)
  const streamRef = useRef(null)

  const room = useRoomContext()
  const { localParticipant } = useLocalParticipant()
  const screenShareTracks = useTracks([
    { source: Track.Source.ScreenShare, withPlaceholder: false },
  ])
  const [muted, setMuted] = useState(false)
  const [screenShareEnabled, setScreenShareEnabled] = useState(false)

  const screenShareTrack = screenShareTracks.find(
    (trackRef) => trackRef.participant?.isLocal,
  )

  // Local camera preview with cleanup
  useEffect(() => {
    let active = true
    const startCamera = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false,
        })
        if (!active) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        streamRef.current = stream
        setCameraError(false)
        if (videoRef.current) {
          videoRef.current.srcObject = stream
          videoRef.current.onloadedmetadata = () => {
            videoRef.current?.play().catch(() => {})
          }
        }
      } catch (err) {
        console.error('Camera access error:', err)
        if (active) setCameraError(true)
      }
    }
    startCamera()
    return () => {
      active = false
      streamRef.current?.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
  }, [])

  // Active speakers & live transcripts (audio playback handled solely by RoomAudioRenderer)
  useEffect(() => {
    if (!room) return

    const handleActiveSpeakers = (speakers) => {
      if (!speakers || speakers.length === 0) {
        setVoiceStatus('idle')
        return
      }
      const hasAgent = speakers.some(
        (s) =>
          s.identity?.toLowerCase().includes('agent') ||
          s.identity?.toLowerCase().includes('interviewer') ||
          s.identity?.startsWith('AW_'),
      )
      setVoiceStatus(hasAgent ? 'speaking' : 'listening')
    }

    const handleTranscription = (transcripts, participant) => {
      if (!transcripts) return
      transcripts.forEach((segment) => {
        const text = segment.text?.trim()
        if (!text) return

        const isAgent = participant
          ? participant.identity?.toLowerCase().includes('agent') ||
            participant.identity?.toLowerCase().includes('interviewer') ||
            participant.identity?.startsWith('AW_')
          : false
        const speaker = isAgent ? 'ai' : 'candidate'
        const segmentId = segment.id || `${speaker}-${Date.now()}`

        setTranscript((prev) => {
          const index = prev.findIndex((t) => t.id === segmentId)
          if (index !== -1) {
            const updated = [...prev]
            updated[index] = { ...updated[index], text, finalized: segment.final }
            return updated
          }
          return [...prev, { id: segmentId, speaker, text, finalized: segment.final }]
        })

        setVoiceStatus(isAgent ? 'speaking' : 'listening')
      })
    }

    room.on('activeSpeakersChanged', handleActiveSpeakers)
    room.on('transcriptionReceived', handleTranscription)

    return () => {
      room.off('activeSpeakersChanged', handleActiveSpeakers)
      room.off('transcriptionReceived', handleTranscription)
    }
  }, [room])

  const onTimerComplete = useCallback(() => {
    setVoiceStatus('idle')
    setPhase(PHASES.COMPLETE)
  }, [])

  const initialSeconds = interview?.duration_minutes ? interview.duration_minutes * 60 : 600
  const { formatted, start, pause, reset, seconds } = useInterviewTimer(initialSeconds, onTimerComplete)

  useEffect(() => {
    let isMounted = true
    const loadInterview = async () => {
      try {
        const data = await interviewService.getInterviewById(interviewId)
        if (!isMounted || !data) return

        const baseQuestions = [...(data.questions || [])]
        const personalized = resumeAnalysis?.personalized_question || resumeAnalysis?.personalizedQuestion
        if (personalized) {
          baseQuestions.unshift({
            id: 'resume-q',
            text: personalized,
            type: 'personalized',
            difficulty: 'medium',
          })
        }

        setInterview(data)
        setQuestions(baseQuestions)
        if (data.duration_minutes) {
          reset(data.duration_minutes * 60)
        }
        start()
      } catch (err) {
        if (isMounted) {
          setLoadError(err?.message || 'Unable to load interview details.')
        }
      }
    }

    loadInterview()
    return () => {
      isMounted = false
    }
  }, [interviewId, resumeAnalysis, reset, start])

  const handleMuteToggle = async () => {
    if (!localParticipant) return
    const nextEnabled = !localParticipant.isMicrophoneEnabled
    await localParticipant.setMicrophoneEnabled(nextEnabled)
    setMuted(!nextEnabled)
  }

  const handleScreenShareToggle = async () => {
    if (!localParticipant) return
    try {
      const nextEnabled = !screenShareEnabled
      await localParticipant.setScreenShareEnabled(nextEnabled)
      setScreenShareEnabled(nextEnabled)
    } catch (err) {
      console.error('Screen share error:', err)
      setScreenShareEnabled(false)
    }
  }

  const handleFinishSession = () => {
    pause()
    setVoiceStatus('idle')
    setEndDialogOpen(false)
    setPhase(PHASES.COMPLETE)
  }

  const handleNextQuestion = () => {
    if (currentIndex < questions.length - 1) {
      setCurrentIndex((prev) => prev + 1)
    } else {
      handleFinishSession()
    }
  }

  const questionProgress = questions.length ? ((currentIndex + 1) / questions.length) * 100 : 0
  const currentQuestion = questions[currentIndex]

  return (
    <div className="min-h-screen bg-bg-base flex flex-col">
      {/* Studio header */}
      <header className="sticky top-0 z-20 border-b border-border-default bg-bg-card/90 backdrop-blur-md px-4 sm:px-6 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <BrandMark size="xs" rounded="md" />
            <span className="text-sm font-semibold text-text-primary truncate max-w-[180px] sm:max-w-xs">
              {interview?.title || 'AI Interview'}
            </span>
            <Badge variant="success" className="inline-flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
              Live
            </Badge>
          </div>
          <div className="flex items-center gap-2.5 sm:gap-4">
            <VoiceStatus status={voiceStatus} />
            <Timer formatted={formatted} warning={seconds < 120} />
            {phase !== PHASES.COMPLETE && (
              <Button
                size="sm"
                variant="outline"
                icon={PhoneOff}
                onClick={() => setEndDialogOpen(true)}
                className="hidden sm:inline-flex"
              >
                End
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl mx-auto w-full p-4 sm:p-6 space-y-6">
        {loadError && (
          <div
            role="alert"
            className="flex items-center gap-2.5 p-3.5 rounded-xl bg-danger/10 text-danger text-sm border border-danger/20"
          >
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{loadError}</span>
          </div>
        )}

        <AvatarProvider>
          {/* Media & Controls Row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Candidate Camera */}
            <div className="rounded-2xl bg-bg-card p-4 border border-border-default shadow-xs">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-text-primary">Candidate Video</h2>
                <Badge variant={cameraError ? 'warning' : 'default'}>
                  {cameraError ? 'Unavailable' : 'Camera On'}
                </Badge>
              </div>
              <div className="relative overflow-hidden rounded-xl bg-brand-deep aspect-video">
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className={`w-full h-full object-cover ${cameraError ? 'hidden' : 'block'}`}
                />
                {cameraError && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center px-4 text-center text-white/75">
                    <VideoOff className="w-7 h-7 mb-2 text-white/60" />
                    <p className="text-xs font-medium">Camera permission unavailable</p>
                    <p className="text-[11px] text-white/50 mt-1">
                      You can still continue using audio.
                    </p>
                  </div>
                )}
              </div>
            </div>

            {/* Session Controls */}
            <div className="rounded-2xl bg-bg-card p-4 border border-border-default shadow-xs flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-sm font-semibold text-text-primary">Session Controls</h2>
                  <span className="text-xs font-medium text-text-muted capitalize">{voiceStatus}</span>
                </div>
                <div className="mb-4 flex flex-wrap gap-1.5 text-[11px]">
                  {['speaking', 'thinking', 'listening', 'idle'].map((status) => (
                    <span
                      key={status}
                      className={`rounded-full border px-2.5 py-1 capitalize transition-colors ${
                        voiceStatus === status
                          ? 'border-brand-primary bg-bg-brand text-brand-primary font-medium'
                          : 'border-border-default text-text-muted'
                      }`}
                    >
                      {status}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex flex-col gap-2">
                <Button
                  size="sm"
                  variant={muted ? 'danger' : 'secondary'}
                  icon={muted ? MicOff : Mic}
                  onClick={handleMuteToggle}
                  className="w-full"
                >
                  {muted ? 'Unmute Microphone' : 'Mute Microphone'}
                </Button>
                {phase !== PHASES.COMPLETE && questions.length > 0 && (
                  <Button
                    size="sm"
                    variant="primary"
                    icon={SkipForward}
                    onClick={handleNextQuestion}
                    className="w-full"
                  >
                    {currentIndex < questions.length - 1 ? 'Next Question' : 'Finish Interview'}
                  </Button>
                )}
                {phase !== PHASES.COMPLETE && (
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={PhoneOff}
                    onClick={() => setEndDialogOpen(true)}
                    className="w-full sm:hidden text-danger hover:bg-danger/10"
                  >
                    End Interview
                  </Button>
                )}
              </div>
            </div>

            {/* Screen Share */}
            <div className="rounded-2xl bg-bg-card p-4 border border-border-default shadow-xs flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-text-primary">Screen Share</h2>
                <Badge variant={screenShareTrack ? 'primary' : 'default'}>
                  {screenShareTrack ? 'Sharing' : 'Off'}
                </Badge>
              </div>
              <div className="relative overflow-hidden rounded-xl bg-brand-deep aspect-video mb-3">
                {screenShareTrack ? (
                  <VideoTrack trackRef={screenShareTrack} className="w-full h-full object-contain" />
                ) : (
                  <div className="h-full flex items-center justify-center px-6 text-center text-xs text-white/60">
                    Share your screen when walking through code or system diagrams.
                  </div>
                )}
              </div>
              <Button
                size="sm"
                variant={screenShareEnabled ? 'danger' : 'secondary'}
                icon={screenShareEnabled ? MonitorOff : Monitor}
                onClick={handleScreenShareToggle}
                className="w-full mt-auto"
              >
                {screenShareEnabled ? 'Stop Screen Share' : 'Start Screen Share'}
              </Button>
            </div>
          </div>

          {/* Interviewer + Question + Transcript */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-4 rounded-2xl border border-border-default bg-bg-card p-5 flex flex-col items-center shadow-xs">
              <AvatarStateManager voiceStatus={voiceStatus} analysisLoading={false} />
              <AvatarContainer />
              <div className="mt-5 w-full space-y-2">
                <ProgressBar value={questionProgress} showLabel />
                <p className="text-xs text-text-muted text-center tabular-nums">
                  Question {questions.length ? Math.min(currentIndex + 1, questions.length) : 0} of {questions.length}
                </p>
              </div>
            </div>

            <div className="lg:col-span-8 space-y-4">
              {phase !== PHASES.COMPLETE && currentQuestion && (
                <QuestionCard
                  question={currentQuestion}
                  index={currentIndex}
                  total={questions.length}
                />
              )}
              <TranscriptBox entries={transcript} />
            </div>
          </div>
        </AvatarProvider>
      </main>

      <ConfirmationDialog
        open={endDialogOpen}
        onClose={() => setEndDialogOpen(false)}
        onConfirm={handleFinishSession}
        title="End interview session?"
        description="Are you sure you want to finish this interview now? You can return to your dashboard afterwards."
        confirmLabel="End Interview"
        variant="danger"
      />

      <AnimatePresence>
        {phase === PHASES.COMPLETE && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-brand-deep/55 backdrop-blur-[2px] flex items-center justify-center p-4 z-50"
          >
            <motion.div
              initial={{ opacity: 0, y: 20, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              className="bg-bg-card border border-border-default rounded-2xl p-8 max-w-md w-full text-center shadow-xl"
            >
              <div className="w-14 h-14 rounded-full bg-success/10 text-success mx-auto mb-4 flex items-center justify-center">
                <CheckCircle2 className="w-7 h-7" />
              </div>
              <h2 className="text-2xl font-bold text-text-primary mb-2">Interview Complete</h2>
              <p className="text-sm text-text-muted mb-6">
                Thank you for completing your screening interview on MockMate Hire.
              </p>
              <Button onClick={() => navigate('/candidate/dashboard')} className="w-full">
                Return to Dashboard
              </Button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function InterviewRoomPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [token, setToken] = useState(null)
  const [url, setUrl] = useState(null)
  const [loadingToken, setLoadingToken] = useState(true)
  const [error, setError] = useState(null)
  const [candidateName] = useState(() => sessionStorage.getItem('candidateName') || 'Candidate')

  useEffect(() => {
    let isMounted = true
    const initSession = async () => {
      try {
        setLoadingToken(true)
        const sessionKey = `sessionId:${id}`
        let sessionId = sessionStorage.getItem(sessionKey)
        if (!sessionId) {
          const sessionData = await interviewService.createInterviewSession(id)
          sessionId = sessionData.session_id
          sessionStorage.setItem(sessionKey, sessionId)
        }

        const data = await livekitService.requestToken({
          interviewId: id,
          identity: candidateName,
          roomName: sessionId,
        })

        if (isMounted) {
          setToken(data.token)
          setUrl(data.url)
        }
      } catch (err) {
        console.error('Failed to initialize LiveKit session:', err)
        if (isMounted) {
          setError(err.message || 'Unable to connect to live interview room')
        }
      } finally {
        if (isMounted) {
          setLoadingToken(false)
        }
      }
    }

    initSession()
    return () => {
      isMounted = false
    }
  }, [id, candidateName])

  if (loadingToken) {
    return <LoadingScreen message="Initializing interview room..." />
  }

  if (error || !token || !url) {
    return (
      <div className="min-h-screen bg-bg-base flex flex-col items-center justify-center p-6 text-center">
        <div className="w-14 h-14 rounded-2xl bg-danger/10 text-danger flex items-center justify-center mb-4">
          <AlertCircle className="w-7 h-7" />
        </div>
        <h2 className="text-2xl font-bold text-text-primary mb-2">Connection Failed</h2>
        <p className="text-sm text-text-muted mb-6 max-w-sm">
          {error || 'Failed to establish connection credentials with the LiveKit server.'}
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Button variant="outline" onClick={() => navigate('/candidate/dashboard')}>
            Back to Dashboard
          </Button>
          <Button onClick={() => window.location.reload()}>Retry Connection</Button>
        </div>
      </div>
    )
  }

  return (
    <LiveKitRoom token={token} serverUrl={url} connect={true} audio={true} video={false}>
      <RoomAudioRenderer />
      <InterviewRoomContent interviewId={id} />
    </LiveKitRoom>
  )
}
