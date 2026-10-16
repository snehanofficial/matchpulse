import { Menu, Plus } from 'lucide-react'
import { Link, useLocation } from 'react-router'
import { Button } from '../ui/Button'

interface TopbarProps {
  onMenuToggle: () => void
}

export function Topbar({ onMenuToggle }: TopbarProps) {
  const location = useLocation()
  const isAnalyzePage = location.pathname === '/analyze'

  return (
    <header className="h-16 bg-white border-b border-[var(--mp-border-color-default)] px-4 sm:px-6 flex items-center justify-between sticky top-0 z-10">
      <div className="flex items-center gap-3">
        <button
          onClick={onMenuToggle}
          className="md:hidden p-2 -ml-2 text-[var(--mp-color-neutral-gray600)] hover:text-[var(--mp-color-neutral-gray900)] rounded-[var(--mp-radius-control)]"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="text-xs font-medium text-[var(--mp-color-neutral-gray500)] hidden sm:block">
          AI-Powered Football Player & Ball Tracking Workstation
        </div>
      </div>

      <div className="flex items-center gap-3">
        {!isAnalyzePage && (
          <Link to="/analyze">
            <Button size="sm" leftIcon={<Plus className="w-4 h-4" />}>
              Analyze Video
            </Button>
          </Link>
        )}
      </div>
    </header>
  )
}
