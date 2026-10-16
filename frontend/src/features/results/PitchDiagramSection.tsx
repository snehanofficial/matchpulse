import { useEffect, useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Download,
  Flame,
  Info,
  Layers,
  Pause,
  Play,
  RotateCcw,
} from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { api } from '../../lib/api-client'

interface PitchDiagramSectionProps {
  jobId: string
  durationSeconds?: number
  className?: string
}

export function PitchDiagramSection({
  jobId,
  durationSeconds = 30.0,
  className = '',
}: PitchDiagramSectionProps) {
  const [loadFailed, setLoadFailed] = useState(false)
  const [drawMode, setDrawMode] = useState<'current' | 'trails' | 'heatmap'>('current')
  const [currentTime, setCurrentTime] = useState(0.0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [showTrails, setShowTrails] = useState(false)
  const [trailSeconds, setTrailSeconds] = useState(2.0)

  // Construct URL based on temporal state
  const diagramUrl = api.getPitchDiagramUrl(jobId, {
    timestamp: drawMode === 'heatmap' ? undefined : Number(currentTime.toFixed(2)),
    show_trails: showTrails || drawMode === 'trails',
    trail_seconds: trailSeconds,
    draw_mode: drawMode,
  })

  // Playback timer
  useEffect(() => {
    if (!isPlaying) return

    const interval = setInterval(() => {
      setCurrentTime((prev) => {
        const next = prev + 0.2
        if (next >= durationSeconds) {
          setIsPlaying(false)
          return durationSeconds
        }
        return Number(next.toFixed(2))
      })
    }, 200)

    return () => clearInterval(interval)
  }, [isPlaying, durationSeconds])

  const stepTime = (delta: number) => {
    setIsPlaying(false)
    setCurrentTime((prev) => {
      const next = Math.max(0, Math.min(durationSeconds, Number((prev + delta).toFixed(2))))
      return next
    })
  }

  return (
    <Card className={className}>
      <CardHeader
        action={
          !loadFailed && (
            <div className="flex items-center gap-2">
              <a
                href={diagramUrl}
                download={`matchpulse_${jobId}_pitch_${drawMode}_${currentTime.toFixed(1)}s.png`}
              >
                <Button size="sm" variant="outline" leftIcon={<Download className="w-3.5 h-3.5" />}>
                  Download Frame
                </Button>
              </a>
            </div>
          )
        }
      >
        <div className="flex items-center gap-2">
          <Compass className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
          <CardTitle>2D Tactical Pitch Mapping (105 m × 68 m)</CardTitle>
        </div>
        <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
          Top-down tactical coordinate representation generated from verified pitch homography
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
            {/* View Mode & Tactical Controls Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-3 p-2.5 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)]">
              <div className="flex items-center gap-1.5">
                <span className="text-xs font-medium text-[var(--mp-color-neutral-gray700)] mr-1">
                  View Layer:
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setDrawMode('current')
                    setShowTrails(false)
                  }}
                  className={`px-2.5 py-1 text-xs font-medium rounded transition-colors ${
                    drawMode === 'current' && !showTrails
                      ? 'bg-[var(--mp-color-brand-primary)] text-white'
                      : 'bg-white text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)] hover:bg-gray-100'
                  }`}
                >
                  Current Positions
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDrawMode('current')
                    setShowTrails(true)
                  }}
                  className={`px-2.5 py-1 text-xs font-medium rounded transition-colors flex items-center gap-1 ${
                    drawMode === 'current' && showTrails
                      ? 'bg-[var(--mp-color-brand-primary)] text-white'
                      : 'bg-white text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)] hover:bg-gray-100'
                  }`}
                >
                  <Layers className="w-3 h-3" />
                  Short Trails ({trailSeconds}s)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDrawMode('heatmap')
                    setIsPlaying(false)
                  }}
                  className={`px-2.5 py-1 text-xs font-medium rounded transition-colors flex items-center gap-1 ${
                    drawMode === 'heatmap'
                      ? 'bg-[var(--mp-color-brand-primary)] text-white'
                      : 'bg-white text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)] hover:bg-gray-100'
                  }`}
                >
                  <Flame className="w-3 h-3" />
                  Movement Heatmap
                </button>
              </div>

              {drawMode !== 'heatmap' && (
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-[var(--mp-color-neutral-gray500)]">Trail Window:</span>
                  <select
                    value={trailSeconds}
                    onChange={(e) => setTrailSeconds(Number(e.target.value))}
                    disabled={!showTrails && drawMode !== 'trails'}
                    className="text-xs bg-white border border-[var(--mp-border-color-default)] rounded px-1.5 py-0.5"
                  >
                    <option value={1.0}>1.0s</option>
                    <option value={2.0}>2.0s</option>
                    <option value={3.0}>3.0s</option>
                  </select>
                </div>
              )}
            </div>

            {/* Pitch Diagram Image Preview */}
            <div className="relative rounded-lg overflow-hidden border border-[var(--mp-border-color-default)] bg-[#1e3a1e] flex items-center justify-center p-2 min-h-[380px]">
              <img
                src={diagramUrl}
                alt={`Tactical pitch diagram at ${currentTime}s`}
                onError={() => setLoadFailed(true)}
                className="max-h-[460px] w-auto object-contain mx-auto rounded shadow-sm"
              />
            </div>

            {/* Temporal Scrubber & Playback Bar */}
            {drawMode !== 'heatmap' && (
              <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-2.5">
                <div className="flex items-center justify-between text-xs text-[var(--mp-color-neutral-gray600)]">
                  <div className="flex items-center gap-2 font-mono">
                    <span className="font-semibold text-[var(--mp-color-brand-primary)] text-sm">
                      {currentTime.toFixed(2)}s
                    </span>
                    <span className="text-[var(--mp-color-neutral-gray400)]">
                      / {durationSeconds.toFixed(1)}s (Frame ~{Math.round(currentTime * 25)})
                    </span>
                  </div>
                  <span className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
                    Single-timestamp tactical snapshot
                  </span>
                </div>

                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => setIsPlaying(!isPlaying)}
                    className="p-1.5 rounded-full bg-[var(--mp-color-brand-primary)] text-white hover:opacity-90 transition-opacity"
                    title={isPlaying ? 'Pause' : 'Play timeline'}
                  >
                    {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 ml-0.5" />}
                  </button>

                  <button
                    type="button"
                    onClick={() => stepTime(-0.2)}
                    className="p-1 rounded bg-white border border-[var(--mp-border-color-default)] hover:bg-gray-100"
                    title="Step back 0.2s"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                  </button>

                  <input
                    type="range"
                    min={0.0}
                    max={durationSeconds}
                    step={0.1}
                    value={currentTime}
                    onChange={(e) => {
                      setIsPlaying(false)
                      setCurrentTime(Number(e.target.value))
                    }}
                    className="flex-1 accent-[var(--mp-color-brand-primary)] cursor-pointer"
                  />

                  <button
                    type="button"
                    onClick={() => stepTime(0.2)}
                    className="p-1 rounded bg-white border border-[var(--mp-border-color-default)] hover:bg-gray-100"
                    title="Step forward 0.2s"
                  >
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIsPlaying(false)
                      setCurrentTime(0.0)
                    }}
                    className="p-1 rounded bg-white border border-[var(--mp-border-color-default)] hover:bg-gray-100"
                    title="Reset to 0.0s"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}

            {/* Pitch Coordinate Information & Legend */}
            <div className="p-3 bg-[var(--mp-color-neutral-gray50)] rounded-[var(--mp-radius-control)] border border-[var(--mp-border-color-default)] space-y-2 text-xs text-[var(--mp-color-neutral-gray600)]">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <span className="font-semibold text-[var(--mp-color-neutral-gray800)]">Legends:</span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#FF1493]" />
                    <span>Team A</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#00BFFF]" />
                    <span>Team B</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#FFA500]" />
                    <span>Referee</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#39FF14]" />
                    <span>Ball</span>
                  </span>
                </div>

                <div className="text-[11px] text-[var(--mp-color-neutral-gray500)]">
                  Origin: (0, 0) top-left touchline • Canonical dimensions: 105.0 m length × 68.0 m width
                </div>
              </div>

              <div className="flex items-start gap-1.5 pt-1 text-[11px] text-[var(--mp-color-neutral-gray500)] border-t border-[var(--mp-border-color-default)]">
                <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[var(--mp-color-brand-primary)]" />
                <span>
                  Tactical positions are mapped onto canonical FIFA coordinates. Historical trails break across camera cuts, track switches, and missing observations to preserve geometric fidelity.
                </span>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
