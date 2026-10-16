import { Activity } from 'lucide-react'

export function App() {
  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div
        className="max-w-md w-full p-6 text-center border"
        style={{
          backgroundColor: 'var(--mp-color-neutral-white)',
          borderColor: 'var(--mp-border-color-default)',
          borderRadius: 'var(--mp-radius-card)',
          boxShadow: 'var(--mp-shadow-card)',
        }}
      >
        <div
          className="inline-flex items-center justify-center w-12 h-12 mb-4 rounded-full"
          style={{
            backgroundColor: 'var(--mp-color-brand-primarySubtle)',
            color: 'var(--mp-color-brand-primary)',
          }}
        >
          <Activity size={24} />
        </div>
        <h1
          className="text-2xl font-bold tracking-tight mb-2"
          style={{ color: 'var(--mp-color-neutral-900)' }}
        >
          MatchPulse
        </h1>
        <p
          className="text-sm mb-4"
          style={{ color: 'var(--mp-color-neutral-gray600)' }}
        >
          AI-powered football player and ball tracking application with attack-transition analysis.
        </p>
        <div
          className="inline-flex items-center px-3 py-1 text-xs font-medium rounded-full"
          style={{
            backgroundColor: 'var(--mp-color-brand-primarySubtle)',
            color: 'var(--mp-color-brand-primary)',
          }}
        >
          Scaffold Initialized
        </div>
      </div>
    </main>
  )
}

export default App
