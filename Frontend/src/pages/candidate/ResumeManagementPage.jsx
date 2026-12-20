import { useCallback, useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  FileText,
  Upload,
  CheckCircle2,
  AlertCircle,
  Clock,
  Sparkles,
  Check,
  X,
} from 'lucide-react'
import {
  Card,
  CardTitle,
  CardDescription,
  Button,
  Badge,
  PageHeader,
  StatusBadge,
  EmptyState,
  ErrorState,
  SkeletonCard,
  Spinner,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '../../components/ui'
import { useToast } from '../../hooks/useToast'
import { candidateService } from '../../services/api/candidateService'

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatDate(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export default function ResumeManagementPage() {
  const { addToast } = useToast()
  const inputRef = useRef(null)
  const [versions, setVersions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  const [dragActive, setDragActive] = useState(false)
  const [selectedFile, setSelectedFile] = useState(null)
  const [uploadState, setUploadState] = useState('idle') // idle | uploading | processing | completed | failed
  const [uploadError, setUploadError] = useState('')
  const [activatingId, setActivatingId] = useState(null)

  const handleRetry = useCallback(() => {
    setLoading(true)
    setError(null)
    setRefreshKey((k) => k + 1)
  }, [])

  useEffect(() => {
    let active = true
    candidateService
      .getResumeVersions()
      .then((res) => {
        if (!active) return
        const list = Array.isArray(res) ? res : res?.versions || []
        setVersions(list)
      })
      .catch((err) => {
        if (active) setError(err?.response?.data?.detail || err?.message || 'Unable to load resume versions')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  const activeVersion = versions.find((v) => v.is_active) || null

  const validateAndSelect = (file) => {
    setUploadError('')
    setUploadState('idle')
    if (!file) return
    const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
    if (!isPdf) {
      setUploadError('Only PDF files (.pdf) are supported.')
      return
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setUploadError('File exceeds the 10 MB upload limit.')
      return
    }
    setSelectedFile(file)
  }

  const handleUpload = async () => {
    if (!selectedFile) return
    setUploadError('')
    setUploadState('uploading')
    try {
      const processingTimer = window.setTimeout(() => {
        setUploadState((curr) => (curr === 'uploading' ? 'processing' : curr))
      }, 450)
      await candidateService.uploadResume(selectedFile)
      window.clearTimeout(processingTimer)
      setUploadState('completed')
      setSelectedFile(null)
      if (inputRef.current) inputRef.current.value = ''
      addToast('Resume uploaded and set as your active version.', 'success')
      setRefreshKey((k) => k + 1)
    } catch (err) {
      setUploadState('failed')
      const message =
        err?.response?.data?.detail || err?.message || 'Failed to upload resume. Please try again.'
      setUploadError(message)
      addToast(message, 'error')
    }
  }

  const handleActivate = async (versionId) => {
    setActivatingId(versionId)
    try {
      await candidateService.activateResumeVersion(versionId)
      addToast('Active resume version updated.', 'success')
      setRefreshKey((k) => k + 1)
    } catch (err) {
      addToast(err?.response?.data?.detail || err?.message || 'Failed to activate resume version', 'error')
    } finally {
      setActivatingId(null)
    }
  }

  return (
    <div className="space-y-6 lg:space-y-8">
      <PageHeader
        title="My Resume"
        description="Upload a new PDF resume, review extracted skills, and manage which version is active for interviews."
      />

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Upload Card */}
        <Card className="lg:col-span-6 flex flex-col">
          <div className="mb-4">
            <CardTitle>Upload New Version</CardTitle>
            <CardDescription>
              Uploading creates a new version and automatically activates it without deleting previous versions.
            </CardDescription>
          </div>

          {uploadError && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-xl border border-danger/25 bg-danger/5 px-4 py-3 text-sm text-danger"
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span className="flex-1">{uploadError}</span>
              <button
                type="button"
                aria-label="Dismiss error"
                onClick={() => setUploadError('')}
                className="text-danger/70 hover:text-danger"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {uploadState === 'completed' && !selectedFile && (
            <div className="mb-4 flex items-center gap-2.5 rounded-xl border border-success/25 bg-success/5 px-4 py-3 text-sm text-success">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>Upload completed and active version updated.</span>
            </div>
          )}

          {!selectedFile ? (
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault()
                setDragActive(false)
                validateAndSelect(e.dataTransfer?.files?.[0])
              }}
              className={`flex-1 min-h-[190px] w-full border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center text-center transition-colors cursor-pointer ${
                dragActive
                  ? 'border-brand-primary bg-bg-brand/50'
                  : 'border-border-default hover:border-brand-primary hover:bg-bg-brand/25'
              }`}
            >
              <div className="w-12 h-12 rounded-xl bg-bg-brand text-brand-primary flex items-center justify-center mb-3">
                <Upload className="w-5 h-5" />
              </div>
              <p className="text-sm font-semibold text-text-primary">
                Drag and drop your PDF resume
              </p>
              <p className="text-xs text-text-muted mt-1">
                or click to browse · PDF up to 10 MB
              </p>
              <input
                ref={inputRef}
                type="file"
                accept=".pdf,application/pdf"
                className="hidden"
                onChange={(e) => validateAndSelect(e.target.files?.[0])}
              />
            </button>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-3 p-4 rounded-xl bg-bg-subtle border border-border-default">
                <div className="w-10 h-10 rounded-lg bg-bg-brand text-brand-primary flex items-center justify-center shrink-0">
                  <FileText className="w-5 h-5" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-text-primary truncate">{selectedFile.name}</p>
                  <p className="text-xs text-text-muted tabular-nums">
                    {formatFileSize(selectedFile.size)} · PDF
                  </p>
                </div>
                {uploadState !== 'uploading' && uploadState !== 'processing' && (
                  <button
                    type="button"
                    aria-label="Remove file"
                    onClick={() => {
                      setSelectedFile(null)
                      setUploadState('idle')
                    }}
                    className="p-1.5 rounded-md text-text-muted hover:text-text-primary hover:bg-bg-card"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>

              {(uploadState === 'uploading' || uploadState === 'processing') && (
                <div className="p-4 rounded-xl bg-bg-brand/40 border border-brand-primary/20 space-y-2">
                  <div className="flex items-center gap-2.5 text-sm font-medium text-brand-primary">
                    <Spinner size="sm" />
                    <span>
                      {uploadState === 'uploading' ? 'Uploading PDF…' : 'Analyzing skills and creating version…'}
                    </span>
                  </div>
                  <div className="h-1.5 bg-bg-subtle rounded-full overflow-hidden">
                    <motion.div
                      className="h-full bg-brand-primary rounded-full"
                      initial={{ width: '15%' }}
                      animate={{ width: uploadState === 'uploading' ? '45%' : '88%' }}
                      transition={{ duration: 0.8 }}
                    />
                  </div>
                </div>
              )}

              <Button
                onClick={handleUpload}
                loading={uploadState === 'uploading' || uploadState === 'processing'}
                icon={Upload}
                className="w-full"
              >
                {uploadState === 'uploading'
                  ? 'Uploading…'
                  : uploadState === 'processing'
                    ? 'Processing…'
                    : 'Upload Resume Version'}
              </Button>
            </div>
          )}
        </Card>

        {/* Active Resume Preview Card */}
        <Card className="lg:col-span-6 flex flex-col">
          <div className="flex items-start justify-between gap-3 mb-4">
            <div>
              <CardTitle>Active Resume</CardTitle>
              <CardDescription>Used for personalizing upcoming AI interviews</CardDescription>
            </div>
            {activeVersion && <Badge variant="success">Active · v{activeVersion.version_number}</Badge>}
          </div>

          {loading ? (
            <SkeletonCard />
          ) : !activeVersion ? (
            <EmptyState
              icon={FileText}
              title="No active resume yet"
              description="Upload your first PDF resume on the left to unlock personalized interview questions."
              className="py-10"
            />
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-3 p-4 rounded-xl bg-bg-base/70 border border-border-default">
                <div className="w-10 h-10 rounded-lg bg-success/10 text-success flex items-center justify-center shrink-0">
                  <FileText className="w-5 h-5" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-text-primary truncate">
                    {activeVersion.original_filename}
                  </p>
                  <p className="text-xs text-text-muted mt-0.5 flex flex-wrap items-center gap-2 tabular-nums">
                    <span>{formatFileSize(activeVersion.file_size_bytes)}</span>
                    <span>·</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {formatDate(activeVersion.uploaded_at)}
                    </span>
                  </p>
                </div>
                <StatusBadge status={activeVersion.processing_status} />
              </div>

              {Array.isArray(activeVersion.skills) && activeVersion.skills.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-text-secondary mb-2">Extracted Skills</p>
                  <div className="flex flex-wrap gap-1.5">
                    {activeVersion.skills.map((skill, idx) => (
                      <Badge key={`${skill}-${idx}`} variant="primary">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {activeVersion.personalized_question && (
                <div className="rounded-xl bg-bg-brand/30 border border-brand-primary/20 p-4">
                  <p className="text-xs font-semibold text-brand-primary flex items-center gap-1.5 mb-1">
                    <Sparkles className="w-3.5 h-3.5" />
                    Sample Personalized Question
                  </p>
                  <p className="text-sm text-text-primary leading-relaxed">
                    {activeVersion.personalized_question}
                  </p>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Version History Table */}
      <Card padding={false} className="overflow-hidden">
        <div className="px-6 py-4 border-b border-border-default flex items-center justify-between gap-4">
          <div>
            <CardTitle>Version History</CardTitle>
            <p className="text-xs text-text-muted mt-0.5">
              Switch back to any previous uploaded version at any time
            </p>
          </div>
          <span className="text-xs text-text-muted tabular-nums">
            {versions.length} {versions.length === 1 ? 'version' : 'versions'}
          </span>
        </div>

        {loading ? (
          <div className="p-6">
            <SkeletonCard />
          </div>
        ) : error ? (
          <div className="p-6">
            <ErrorState title="Could not load version history" message={error} onRetry={handleRetry} />
          </div>
        ) : versions.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No resume versions yet"
            description="Every PDF you upload will be tracked here with its timestamp and processing status."
            className="py-12"
          />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Version</TableHead>
                  <TableHead>Filename</TableHead>
                  <TableHead>Size</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Uploaded</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {versions.map((v) => (
                  <TableRow key={v.id}>
                    <TableCell className="tabular-nums font-semibold text-text-primary">
                      <div className="flex items-center gap-2">
                        <span>v{v.version_number}</span>
                        {v.is_active && <Badge variant="success">Active</Badge>}
                      </div>
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-text-primary">
                      {v.original_filename}
                    </TableCell>
                    <TableCell className="tabular-nums text-text-secondary">
                      {formatFileSize(v.file_size_bytes)}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={v.processing_status} />
                    </TableCell>
                    <TableCell className="tabular-nums text-text-muted">
                      {formatDate(v.uploaded_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      {v.is_active ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-success">
                          <Check className="w-3.5 h-3.5" /> Current
                        </span>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          loading={activatingId === v.id}
                          onClick={() => handleActivate(v.id)}
                        >
                          Set Active
                        </Button>
                      )}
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
