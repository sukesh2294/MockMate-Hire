import { motion } from 'framer-motion'
import { BrainCircuit, ShieldCheck, BarChart3 } from 'lucide-react'
import { BRAND_NAME, BrandLogo } from '../components/brand/BrandLogo'

const VALUE_PROPS = [
  {
    icon: BrainCircuit,
    title: 'AI-powered interviews',
    description: 'Structured, role-aware conversations that adapt smoothly to every candidate.',
  },
  {
    icon: ShieldCheck,
    title: 'Intelligent candidate evaluation',
    description: 'Evidence-based scoring focused strictly on job-relevant responses and skills.',
  },
  {
    icon: BarChart3,
    title: 'Data-driven recruitment',
    description: 'Clear interview reports and pipeline visibility so hiring teams decide with confidence.',
  },
]

function InterviewSignalGraphic() {
  return (
    <div
      aria-hidden="true"
      className="relative rounded-2xl border border-white/10 bg-white/[0.04] p-5 backdrop-blur-sm overflow-hidden"
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-success" />
          <span className="text-[11px] font-medium text-white/75 tracking-wide uppercase">
            Interview Intelligence Signal
          </span>
        </div>
        <span className="text-[11px] text-white/45 font-mono">Live session</span>
      </div>
      <svg
        viewBox="0 0 360 72"
        className="w-full h-16"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient id="mm-signal" x1="0" y1="0" x2="360" y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#8B7CFF" stopOpacity="0.25" />
            <stop offset="45%" stopColor="#635BFF" stopOpacity="1" />
            <stop offset="100%" stopColor="#8B7CFF" stopOpacity="0.3" />
          </linearGradient>
        </defs>
        {[
          12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 144, 156, 168, 180,
          192, 204, 216, 228, 240, 252, 264, 276, 288, 300, 312, 324, 336, 348,
        ].map((x, idx) => {
          const heights = [10, 16, 24, 18, 34, 46, 30, 22, 40, 56, 44, 28, 50, 62, 42, 34, 54, 46, 26, 38, 48, 30, 20, 34, 24, 18, 14, 12, 10]
          const h = heights[idx % heights.length]
          return (
            <rect
              key={x}
              x={x - 2}
              y={(72 - h) / 2}
              width="4"
              height={h}
              rx="2"
              fill="url(#mm-signal)"
            />
          )
        })}
      </svg>
      <div className="mt-4 grid grid-cols-3 gap-2.5">
        {['Resume Sync', 'Question Plan', 'Evidence Report'].map((label) => (
          <div
            key={label}
            className="rounded-lg bg-white/[0.05] border border-white/[0.08] px-2.5 py-2 text-center"
          >
            <p className="text-[11px] font-medium text-white/80 truncate">{label}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

export function AuthLayout({ children, title, subtitle, badge }) {
  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-bg-base">
      {/* Left Brand Panel */}
      <div className="hidden lg:flex lg:col-span-6 xl:col-span-5 relative flex-col justify-between p-10 xl:p-14 bg-brand-deep text-white overflow-hidden">
        {/* Subtle radial glow */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-32 -left-24 w-[28rem] h-[28rem] rounded-full"
          style={{
            background: 'radial-gradient(circle, rgba(99, 91, 255, 0.32) 0%, rgba(99, 91, 255, 0) 70%)',
          }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-40 -right-24 w-[26rem] h-[26rem] rounded-full"
          style={{
            background: 'radial-gradient(circle, rgba(139, 124, 255, 0.22) 0%, rgba(139, 124, 255, 0) 70%)',
          }}
        />

        <div className="relative z-10">
          <BrandLogo to="/" inverted subtitle="AI Recruitment Platform" />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: [0.2, 0, 0, 1] }}
          className="relative z-10 my-10 space-y-8 max-w-md"
        >
          <div>
            <h2 className="text-3xl xl:text-[2.15rem] font-bold tracking-tight leading-[1.18] text-white">
              Hire smarter with evidence-based AI interviews
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-white/70">
              {BRAND_NAME} brings structured screening, real-time voice interviews, and transparent
              evaluation reports into one unified workspace.
            </p>
          </div>

          <InterviewSignalGraphic />

          <ul className="space-y-4">
            {VALUE_PROPS.map(({ icon: Icon, title: itemTitle, description }) => (
              <li key={itemTitle} className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-brand-primary/20 border border-brand-tint/30 flex items-center justify-center shrink-0 mt-0.5">
                  <Icon className="w-4 h-4 text-brand-tint" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-white">{itemTitle}</p>
                  <p className="text-xs text-white/60 leading-relaxed mt-0.5">{description}</p>
                </div>
              </li>
            ))}
          </ul>
        </motion.div>

        <div className="relative z-10 flex items-center justify-between text-xs text-white/45 border-t border-white/10 pt-5">
          <span>© {new Date().getFullYear()} {BRAND_NAME}</span>
          <span>Structured Hiring Intelligence</span>
        </div>
      </div>

      {/* Right Authentication Column */}
      <div className="lg:col-span-6 xl:col-span-7 flex flex-col min-h-screen bg-bg-base">
        <div className="flex items-center justify-between px-6 py-5 lg:hidden">
          <BrandLogo to="/" size="sm" />
        </div>

        <div className="flex-1 flex items-center justify-center px-4 sm:px-8 py-8 lg:py-12">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25 }}
            className="w-full max-w-[420px]"
          >
            <div className="rounded-2xl border border-border-default bg-bg-card p-6 sm:p-8 shadow-md">
              <div className="mb-6">
                {badge && <div className="mb-3">{badge}</div>}
                {title && (
                  <h1 className="text-[1.6rem] font-bold tracking-tight text-text-primary leading-tight">
                    {title}
                  </h1>
                )}
                {subtitle && (
                  <p className="mt-1.5 text-sm text-text-muted leading-relaxed">
                    {subtitle}
                  </p>
                )}
              </div>

              {children}
            </div>

            <p className="text-center text-xs text-text-subtle mt-6 lg:hidden">
              © {new Date().getFullYear()} {BRAND_NAME}
            </p>
          </motion.div>
        </div>
      </div>
    </div>
  )
}
