import { useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { FileText, Upload, Sparkles, CheckCircle2, AlertCircle, X } from 'lucide-react'
import { Button, Card, CardTitle, Badge, Spinner } from '../ui'

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

export function ResumeUpload({ onComplete, onAnalyze }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [dragActive, setDragActive] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)

  const validateAndSelect = (selected) => {
    setError('')
    if (!selected) return
    const isPdf = selected.type === 'application/pdf' || selected.name.toLowerCase().endsWith('.pdf')
    if (!isPdf) {
      setError('Please upload a PDF document (.pdf).')
      return
    }
    if (selected.size > MAX_FILE_SIZE_BYTES) {
      setError('File exceeds the 10 MB limit. Please upload a smaller PDF.')
      return
    }
    setFile(selected)
    setAnalysis(null)
  }

  const handleFile = (e) => {
    validateAndSelect(e.target.files?.[0])
  }

  const handleDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    validateAndSelect(e.dataTransfer?.files?.[0])
  }

  const handleAnalyze = async () => {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const result = await onAnalyze(file)
      const data = result?.resume || result || {}
      const skills = Array.isArray(data.skills) ? data.skills : []
      const insight =
        data.insight ||
        (skills.length > 0
          ? `Demonstrates core experience in ${skills.slice(0, 3).join(', ')}.`
          : 'Parsed candidate technical profile successfully.')
      const question =
        data.personalizedQuestion ||
        data.personalized_question ||
        'Could you walk through one of the technical projects highlighted on your resume?'

      setAnalysis({
        ...data,
        skills,
        insight,
        personalizedQuestion: question,
        rawResult: result,
      })
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Error processing resume upload. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardTitle className="mb-1.5">Upload Your Resume</CardTitle>
      <p className="text-sm text-text-muted mb-5">
        Upload a PDF resume so the AI interviewer can personalize questions to your background.
      </p>

      {error && (
        <div
          role="alert"
          className="mb-4 flex items-start gap-2.5 rounded-xl border border-danger/25 bg-danger/5 px-4 py-3 text-sm text-danger"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span className="flex-1">{error}</span>
          <button
            type="button"
            aria-label="Dismiss error"
            onClick={() => setError('')}
            className="text-danger/70 hover:text-danger"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {!file ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragActive(true)
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`w-full border-2 border-dashed rounded-xl p-10 text-center transition-colors cursor-pointer ${
            dragActive
              ? 'border-brand-primary bg-bg-brand/50'
              : 'border-border-default hover:border-brand-primary hover:bg-bg-brand/25'
          }`}
        >
          <div className="w-12 h-12 rounded-xl bg-bg-brand text-brand-primary flex items-center justify-center mx-auto mb-3">
            <Upload className="w-5 h-5" />
          </div>
          <p className="text-sm font-semibold text-text-primary">Drop your PDF resume here</p>
          <p className="text-xs text-text-muted mt-1">or click to browse · PDF up to 10 MB</p>
          <input ref={inputRef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleFile} />
        </button>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-3 p-4 rounded-xl bg-bg-subtle border border-border-default">
            <div className="w-10 h-10 rounded-lg bg-bg-brand text-brand-primary flex items-center justify-center shrink-0">
              <FileText className="w-5 h-5" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-text-primary truncate">{file.name}</p>
              <p className="text-xs text-text-muted tabular-nums">
                {(file.size / 1024).toFixed(1)} KB · PDF
              </p>
            </div>
            <Badge variant="success">Ready</Badge>
            {!loading && !analysis && (
              <button
                type="button"
                aria-label="Remove selected file"
                onClick={() => {
                  setFile(null)
                  setError('')
                }}
                className="p-1.5 rounded-md text-text-muted hover:text-text-primary hover:bg-bg-card"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {!analysis && !loading && (
            <Button onClick={handleAnalyze} className="w-full" icon={Sparkles}>
              Upload &amp; Analyze Resume
            </Button>
          )}
        </div>
      )}

      {loading && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="mt-5 p-5 rounded-xl bg-bg-brand/40 border border-brand-primary/20"
        >
          <div className="flex items-center gap-3 mb-3">
            <Spinner size="sm" />
            <span className="text-sm font-medium text-brand-primary">Processing your resume…</span>
          </div>
          <div className="h-1.5 bg-bg-subtle rounded-full overflow-hidden">
            <motion.div
              className="h-full bg-brand-primary rounded-full"
              initial={{ width: '10%' }}
              animate={{ width: '92%' }}
              transition={{ duration: 2, ease: 'easeInOut' }}
            />
          </div>
          <p className="text-xs text-text-muted mt-2">
            Validating PDF structure and extracting skills and experience.
          </p>
        </motion.div>
      )}

      {analysis && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-5 space-y-4"
        >
          <div className="p-4 rounded-xl bg-success/5 border border-success/20">
            <div className="flex items-center gap-2 mb-1.5">
              <CheckCircle2 className="w-4 h-4 text-success" />
              <span className="text-sm font-semibold text-success">Resume analyzed successfully</span>
            </div>
            <p className="text-sm text-text-secondary leading-relaxed">&ldquo;{analysis.insight}&rdquo;</p>
          </div>

          {Array.isArray(analysis.skills) && analysis.skills.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {analysis.skills.map((skill, index) => (
                <Badge key={`${skill}-${index}`} variant="primary">
                  {skill}
                </Badge>
              ))}
            </div>
          )}

          <div className="p-4 rounded-xl bg-bg-brand/30 border border-brand-primary/20">
            <p className="text-xs font-semibold text-brand-primary mb-1">Personalized Question Preview</p>
            <p className="text-sm text-text-primary leading-relaxed">{analysis.personalizedQuestion}</p>
          </div>

          <Button onClick={() => onComplete(analysis.rawResult || analysis)} className="w-full">
            Continue to Interview
          </Button>
        </motion.div>
      )}
    </Card>
  )
}
