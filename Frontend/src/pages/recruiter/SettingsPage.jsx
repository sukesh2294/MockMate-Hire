import { useState } from 'react'
import { Bell, Globe, Shield, Palette } from 'lucide-react'
import { Card, CardTitle, CardDescription } from '../../components/ui/Card'
import { Tabs } from '../../components/ui/Tabs'
import { Select } from '../../components/ui/Select'
import { Button } from '../../components/ui/Button'
import { useToast } from '../../hooks/useToast'

const STORAGE_KEY = 'mockmate-workspace-preferences'

const DEFAULT_PREFERENCES = {
  notifyCompletions: true,
  notifyWeeklySummary: true,
  notifyScoreAlerts: true,
  defaultDuration: '30',
  scoreThreshold: '75',
  timezone: 'utc',
}

function loadPreferences() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return DEFAULT_PREFERENCES
    return { ...DEFAULT_PREFERENCES, ...JSON.parse(raw) }
  } catch {
    return DEFAULT_PREFERENCES
  }
}

const settingsTabs = [
  { id: 'notifications', label: 'Notifications' },
  { id: 'preferences', label: 'Preferences' },
  { id: 'security', label: 'Security' },
]

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState('notifications')
  const [prefs, setPrefs] = useState(loadPreferences)
  const { addToast } = useToast()

  const handleSave = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs))
      addToast('Preferences saved in this browser', 'success')
    } catch {
      addToast('Unable to save browser preferences', 'error')
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-text-primary">Settings</h2>
        <p className="text-sm text-text-muted mt-1">
          Configure your MockMate workspace. Preferences below are stored locally in this browser until server-side workspace settings are enabled.
        </p>
      </div>

      <Tabs tabs={settingsTabs} activeTab={activeTab} onChange={setActiveTab} />

      {activeTab === 'notifications' && (
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <Bell className="w-5 h-5 text-brand-primary" />
            <div>
              <CardTitle>Notification Preferences</CardTitle>
              <CardDescription>Choose which updates you prefer to track locally.</CardDescription>
            </div>
          </div>
          <div className="space-y-4">
            {[
              { key: 'notifyCompletions', label: 'New candidate completions', desc: 'Get notified when a candidate finishes an interview' },
              { key: 'notifyWeeklySummary', label: 'Weekly summary reports', desc: 'Receive a weekly digest of hiring activity' },
              { key: 'notifyScoreAlerts', label: 'Score threshold alerts', desc: 'Alert when a candidate scores above your threshold' },
            ].map((item) => (
              <label key={item.key} className="flex items-start gap-3 p-3 rounded-lg hover:bg-bg-subtle cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(prefs[item.key])}
                  onChange={(e) => setPrefs((prev) => ({ ...prev, [item.key]: e.target.checked }))}
                  className="mt-1 w-4 h-4 rounded text-brand-primary"
                />
                <div>
                  <p className="text-sm font-medium text-text-primary">{item.label}</p>
                  <p className="text-xs text-text-muted">{item.desc}</p>
                </div>
              </label>
            ))}
          </div>
        </Card>
      )}

      {activeTab === 'preferences' && (
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <Palette className="w-5 h-5 text-brand-primary" />
            <div>
              <CardTitle>Workspace Preferences</CardTitle>
              <CardDescription>Customize your hiring workflow defaults.</CardDescription>
            </div>
          </div>
          <div className="space-y-4">
            <Select
              label="Default Interview Duration"
              options={[
                { value: '15', label: '15 minutes' },
                { value: '30', label: '30 minutes' },
                { value: '45', label: '45 minutes' },
              ]}
              value={prefs.defaultDuration}
              onChange={(e) => setPrefs((prev) => ({ ...prev, defaultDuration: e.target.value }))}
            />
            <Select
              label="Score Threshold for Recommendations"
              options={[
                { value: '70', label: '70% and above' },
                { value: '75', label: '75% and above' },
                { value: '80', label: '80% and above' },
              ]}
              value={prefs.scoreThreshold}
              onChange={(e) => setPrefs((prev) => ({ ...prev, scoreThreshold: e.target.value }))}
            />
            <div className="flex items-center gap-3">
              <Globe className="w-4 h-4 text-text-muted" />
              <Select
                label="Timezone"
                options={[
                  { value: 'utc', label: 'UTC' },
                  { value: 'est', label: 'Eastern Time' },
                  { value: 'pst', label: 'Pacific Time' },
                ]}
                value={prefs.timezone}
                onChange={(e) => setPrefs((prev) => ({ ...prev, timezone: e.target.value }))}
              />
            </div>
          </div>
        </Card>
      )}

      {activeTab === 'security' && (
        <Card>
          <div className="flex items-center gap-3 mb-6">
            <Shield className="w-5 h-5 text-brand-primary" />
            <div>
              <CardTitle>Security</CardTitle>
              <CardDescription>Manage security and access settings.</CardDescription>
            </div>
          </div>
          <div className="space-y-4 text-sm text-text-secondary">
            <p>Account security is managed through your authentication provider. Use the Profile page to update your password and enable two-factor authentication.</p>
            <div className="p-4 bg-bg-subtle rounded-lg">
              <p className="font-medium text-text-primary mb-1">Data Retention</p>
              <p className="text-text-muted">Interview recordings and transcripts follow your workspace database retention policy.</p>
            </div>
          </div>
        </Card>
      )}

      <div className="flex justify-end">
        <Button onClick={handleSave}>Save Browser Preferences</Button>
      </div>
    </div>
  )
}
