import { useEffect, useState } from 'react'
import { Moon, Sun } from 'lucide-react'
import { IconButton } from './IconButton'

const THEME_KEY = 'mockmate-theme'

function getInitialTheme() {
  if (typeof window === 'undefined') return 'light'
  const stored = window.localStorage.getItem(THEME_KEY)
  if (stored === 'dark' || stored === 'light') return stored
  return 'light'
}

export function ThemeToggle() {
  const [theme, setTheme] = useState(getInitialTheme)

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'dark') {
      root.setAttribute('data-theme', 'dark')
    } else {
      root.removeAttribute('data-theme')
    }
    window.localStorage.setItem(THEME_KEY, theme)
  }, [theme])

  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <IconButton
      icon={theme === 'dark' ? Sun : Moon}
      label={`Switch to ${next} mode`}
      onClick={() => setTheme(next)}
    />
  )
}
