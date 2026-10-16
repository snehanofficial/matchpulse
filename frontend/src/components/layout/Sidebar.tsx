import { NavLink } from 'react-router'
import {
  LayoutDashboard,
  UploadCloud,
  BarChart3,
  Compass,
  Settings,
  Activity,
  CheckCircle2,
  AlertCircle,
  X,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api-client'

interface SidebarProps {
  isOpen?: boolean
  onClose?: () => void
}

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const { data: health, isSuccess, isError } = useQuery({
    queryKey: ['health'],
    queryFn: () => api.getHealth(),
    refetchInterval: 30000,
  })

  const navItems = [
    { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
    { to: '/analyze', label: 'Analyze Video', icon: UploadCloud },
    { to: '/results', label: 'Analysis Results', icon: BarChart3 },
    { to: '/calibration', label: 'Pitch Calibration', icon: Compass },
    { to: '/settings', label: 'Settings / About', icon: Settings },
  ]

  const navContent = (
    <div className="flex flex-col h-full bg-white border-r border-[var(--mp-border-color-default)] w-[var(--mp-layout-sidebarWidth)]">
      {/* Brand Header */}
      <div className="h-16 px-5 border-b border-[var(--mp-border-color-default)] flex items-center justify-between">
        <NavLink to="/" className="flex items-center gap-2.5 focus-visible:outline-none" onClick={onClose}>
          <div className="w-8 h-8 rounded-lg bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)] flex items-center justify-center font-bold">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <span className="font-bold text-base text-[var(--mp-color-neutral-gray900)] tracking-tight block leading-none">
              MatchPulse
            </span>
            <span className="text-[10px] text-[var(--mp-color-neutral-gray500)] font-medium">
              Football Video Analysis
            </span>
          </div>
        </NavLink>
        {onClose && (
          <button
            onClick={onClose}
            className="md:hidden p-1.5 text-[var(--mp-color-neutral-gray500)] hover:text-[var(--mp-color-neutral-gray900)] rounded-[var(--mp-radius-control)]"
            aria-label="Close menu"
          >
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main Navigation">
        {navItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-[var(--mp-radius-control)] text-sm font-medium transition-colors select-none ${
                  isActive
                    ? 'bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)]'
                    : 'text-[var(--mp-color-neutral-gray700)] hover:bg-[var(--mp-color-neutral-gray100)] hover:text-[var(--mp-color-neutral-gray900)]'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          )
        })}
      </nav>

      {/* Backend Status footer */}
      <div className="p-4 border-t border-[var(--mp-border-color-default)] bg-[var(--mp-color-neutral-gray50)]">
        <div className="flex items-center justify-between text-xs">
          <span className="text-[var(--mp-color-neutral-gray500)] font-medium">Backend Engine</span>
          {isSuccess ? (
            <span className="inline-flex items-center gap-1 text-[var(--mp-color-brand-primary)] font-medium">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Online ({health.device.toUpperCase()})</span>
            </span>
          ) : isError ? (
            <span className="inline-flex items-center gap-1 text-[var(--mp-color-semantic-error)] font-medium">
              <AlertCircle className="w-3.5 h-3.5" />
              <span>Disconnected</span>
            </span>
          ) : (
            <span className="text-[var(--mp-color-neutral-gray400)]">Connecting...</span>
          )}
        </div>
      </div>
    </div>
  )

  return (
    <>
      {/* Desktop Persistent Sidebar */}
      <aside className="hidden md:block shrink-0 h-screen sticky top-0 z-20">
        {navContent}
      </aside>

      {/* Mobile Drawer Overlay */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-40 md:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Mobile Slide-in Drawer */}
      <div
        className={`fixed inset-y-0 left-0 z-50 transform md:hidden transition-transform duration-200 ease-in-out ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {navContent}
      </div>
    </>
  )
}
