import { useState } from 'react'
import { Compass, Download, Info } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { api } from '../../lib/api-client'

interface PitchDiagramSectionProps {
  jobId: string
  className?: string
}

export function PitchDiagramSection({ jobId, className = '' }: PitchDiagramSectionProps) {
  const [loadFailed, setLoadFailed] = useState(false)
  const diagramUrl = api.getPitchDiagramUrl(jobId)

  return (
    <Card className={className}>
      <CardHeader
        action={
          !loadFailed && (
            <a href={diagramUrl} download={`matchpulse_${jobId}_pitch_diagram.png`}>
              <Button size="sm" variant="outline" leftIcon={<Download className="w-3.5 h-3.5" />}>
                Download Pitch Diagram
              </Button>
            </a>
          )
        }
      >
        <div className="flex items-center gap-2">
          <Compass className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
          <CardTitle>2D Tactical Pitch Mapping (105 m × 68 m)</CardTitle>
        </div>
        <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
          Top-down tactical coordinate representation generated from pitch homography
        </p>
      </CardHeader>

      <CardContent>
        {loadFailed ? (
          <EmptyState
            icon={<Compass className="w-6 h-6 text-[var(--mp-color-neutral-gray400)]" />}
            title="Pitch Diagram Not Available"
            description="Pitch calibration was not supplied or automated pitch keypoint detection was insufficient for this video. Calibrate camera viewpoints via the Pitch Calibration tab to generate 2D tactical maps."
          />
        ) : (
          <div className="space-y-4">
            <div className="relative rounded-lg overflow-hidden border border-[var(--mp-border-color-default)] bg-[#1e3a1e] flex items-center justify-center p-2">
              <img
                src={diagramUrl}
                alt={`Pitch diagram for job ${jobId}`}
                onError={() => setLoadFailed(true)}
                className="max-h-[480px] w-auto object-contain mx-auto rounded"
              />
            </div>

            {/* Pitch Coordinate Information & Legend */}
            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-2 text-xs text-[var(--mp-color-neutral-gray600)]">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <span className="font-semibold text-[var(--mp-color-neutral-gray800)]">Legends:</span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#2563EB]" />
                    <span>Team A</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#DC2626]" />
                    <span>Team B</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                    <span>Ball</span>
                  </span>
                </div>

                <div className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
                  Origin: (0, 0) top-left touchline • Pitch dimensions: 105.0 m length × 68.0 m width
                </div>
              </div>

              <div className="flex items-start gap-1.5 pt-1 text-[11px] text-[var(--mp-color-neutral-gray500)] border-t border-[var(--mp-border-color-default)]">
                <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[var(--mp-color-brand-primary)]" />
                <span>
                  Mapped positions depend directly on camera homography stability. Out-of-bounds player positions and airborne ball observations reflect projection tolerance.
                </span>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
