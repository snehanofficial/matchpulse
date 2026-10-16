import { useQuery } from '@tanstack/react-query'
import {
  Cpu,
  Database,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Palette,
  Shield,
  Layers,
} from 'lucide-react'
import { api } from '../lib/api-client'
import { PageHeader } from '../components/layout/PageHeader'
import { Card, CardHeader, CardTitle, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'

export function SettingsPage() {
  const {
    data: health,
    isLoading,
    isRefetching,
    refetch,
  } = useQuery({
    queryKey: ['health'],
    queryFn: () => api.getHealth(),
  })

  return (
    <div className="max-w-4xl space-y-6">
      <PageHeader
        title="Settings & System Diagnostics"
        description="View MatchPulse computer vision engine health, inference device parameters, and design tokens."
        breadcrumbs={[
          { label: 'Overview', href: '/' },
          { label: 'Settings / About' },
        ]}
        actions={
          <Button
            size="sm"
            variant="outline"
            leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isRefetching ? 'animate-spin' : ''}`} />}
            onClick={() => refetch()}
            disabled={isLoading || isRefetching}
          >
            Refresh Status
          </Button>
        }
      />

      {/* Backend Engine Diagnostics */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>FastAPI Backend Inference Engine</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Real-time status reported by <code className="font-mono text-[11px]">/api/health</code>
          </p>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <span className="text-[var(--mp-color-neutral-gray500)]">Engine Status</span>
              <div>
                {isLoading ? (
                  <span className="text-xs text-[var(--mp-color-neutral-gray400)]">Connecting...</span>
                ) : health?.status === 'ok' ? (
                  <Badge variant="success">Operational</Badge>
                ) : (
                  <Badge variant="error">Unreachable</Badge>
                )}
              </div>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <span className="text-[var(--mp-color-neutral-gray500)]">Inference Device</span>
              <p className="font-semibold text-sm text-[var(--mp-color-neutral-gray900)] uppercase font-mono">
                {health?.device || '—'}
              </p>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <span className="text-[var(--mp-color-neutral-gray500)]">YOLO Weights Ready</span>
              <div>
                {health?.model_ready ? (
                  <span className="inline-flex items-center gap-1 text-[var(--mp-color-brand-primary)] font-medium">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Models Loaded
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-amber-600 font-medium">
                    <AlertCircle className="w-3.5 h-3.5" />
                    Weights Missing
                  </span>
                )}
              </div>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-1">
              <span className="text-[var(--mp-color-neutral-gray500)]">Version</span>
              <p className="font-semibold text-sm text-[var(--mp-color-neutral-gray900)] font-mono">
                v{health?.version || '0.1.0'}
              </p>
            </div>
          </div>

          <div className="p-3.5 bg-white rounded border border-[var(--mp-border-color-default)] space-y-2 text-xs">
            <span className="font-semibold text-[var(--mp-color-neutral-gray800)] block">
              Configured API Base URL
            </span>
            <code className="text-xs bg-[var(--mp-color-neutral-gray100)] px-2 py-1 rounded block text-[var(--mp-color-neutral-gray800)] font-mono">
              {api.getBaseUrl() || '(Same origin proxy: /api -> http://127.0.0.1:8000)'}
            </code>
          </div>
        </CardContent>
      </Card>

      {/* Storage Architecture */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Storage & Runtime Architecture</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Data artifacts maintained on the host filesystem
          </p>
        </CardHeader>

        <CardContent className="space-y-3 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
              <strong className="block text-[var(--mp-color-neutral-gray900)] mb-0.5">Upload Staging</strong>
              <code className="text-[11px] font-mono text-[var(--mp-color-neutral-gray600)]">data/uploads/</code>
              <p className="text-[11px] text-[var(--mp-color-neutral-gray500)] mt-1">
                Streamed uploads with extension & OpenCV validation.
              </p>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
              <strong className="block text-[var(--mp-color-neutral-gray900)] mb-0.5">Job Artifacts</strong>
              <code className="text-[11px] font-mono text-[var(--mp-color-neutral-gray600)]">data/outputs/&#123;job_id&#125;/</code>
              <p className="text-[11px] text-[var(--mp-color-neutral-gray500)] mt-1">
                Annotated MP4, observations JSON, and pitch diagrams.
              </p>
            </div>

            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded border border-[var(--mp-border-color-default)]">
              <strong className="block text-[var(--mp-color-neutral-gray900)] mb-0.5">Model Repository</strong>
              <code className="text-[11px] font-mono text-[var(--mp-color-neutral-gray600)]">data/models/</code>
              <p className="text-[11px] text-[var(--mp-color-neutral-gray500)] mt-1">
                YOLOv8 player, ball, and pitch landmark weights.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Design System & Accessibility Compliance */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Palette className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <CardTitle>Design Tokens & Visual Standards</CardTitle>
          </div>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Grounded in <code className="font-mono text-[11px]">matchpulse-design-tokens.json</code>
          </p>
        </CardHeader>

        <CardContent className="space-y-3 text-xs text-[var(--mp-color-neutral-gray600)] leading-relaxed">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--mp-color-neutral-gray900)]">
                <Shield className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
                <span>WCAG 2.2 AA Contrast & Signals</span>
              </div>
              <p className="text-[11px]">
                High-contrast graphite typography (<code className="font-mono">#111827</code>) on neutral surfaces. All color codes are paired with text labels and semantic badges.
              </p>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--mp-color-neutral-gray900)]">
                <Layers className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
                <span>Evidence-First Aesthetic</span>
              </div>
              <p className="text-[11px]">
                Restrained green product accents (<code className="font-mono">#15803D</code>), no AI sparkles, no decorative gradients, and honest empty states for uncalibrated footage.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
