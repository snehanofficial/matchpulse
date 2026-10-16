import { useState } from 'react'
import {
  Film,
  Download,
  Trash2,
  AlertTriangle,
  Clock,
  Compass,
  Play,
  RefreshCw,
  X,
  FileVideo,
} from 'lucide-react'
import type { ReplayMetadata } from '../../types'
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { api } from '../../lib/api-client'
import { formatBytes, formatNumber } from '../../lib/formatters'

interface ReplaysGalleryProps {
  jobId: string
  replays: ReplayMetadata[]
  onDeleteReplay: (replayId: string) => Promise<void>
  onRetryReplay?: (eventId: string, includeRadar: boolean) => Promise<void>
  className?: string
}

export function ReplaysGallery({
  jobId,
  replays,
  onDeleteReplay,
  onRetryReplay,
  className = '',
}: ReplaysGalleryProps) {
  const [activePlayingId, setActivePlayingId] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  const activeReplay = replays.find((r) => r.replay_id === activePlayingId) || null

  const handleDelete = async (replayId: string) => {
    setDeletingId(replayId)
    try {
      await onDeleteReplay(replayId)
      if (activePlayingId === replayId) {
        setActivePlayingId(null)
      }
      setConfirmDeleteId(null)
    } finally {
      setDeletingId(null)
    }
  }

  const getStatusBadgeVariant = (status: string): 'success' | 'warning' | 'error' | 'info' => {
    switch (status) {
      case 'completed':
        return 'success'
      case 'processing':
        return 'info'
      case 'queued':
        return 'warning'
      case 'failed':
        return 'error'
      default:
        return 'info'
    }
  }

  const getRadarBadge = (rep: ReplayMetadata) => {
    if (rep.radar_status === 'rendered') {
      return (
        <Badge variant="success" className="flex items-center gap-1 text-[11px]">
          <Compass className="w-3 h-3" />
          <span>Radar Overlaid</span>
        </Badge>
      )
    }
    if (rep.radar_status === 'unavailable') {
      return (
        <span title={rep.radar_notes || 'Pitch mapping unavailable for this event window'}>
          <Badge variant="warning" className="flex items-center gap-1 text-[11px]">
            <AlertTriangle className="w-3 h-3" />
            <span>Radar Unavailable</span>
          </Badge>
        </span>
      )
    }
    return (
      <Badge variant="neutral" className="text-[11px]">
        <span>No Radar</span>
      </Badge>
    )
  }

  if (replays.length === 0) {
    return (
      <Card className={className}>
        <CardContent className="py-10">
          <EmptyState
            icon={<Film className="w-8 h-8 text-[var(--mp-color-neutral-gray400)]" />}
            title="No Replays Generated Yet"
            description="Select candidate transition events above and click 'Generate Replay Clips' to extract browser-compatible MP4 clips with optional tactical radar overlays."
          />
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className={className}>
      <CardHeader className="flex flex-row items-center justify-between pb-3 border-b border-[var(--mp-border-color-default)]">
        <div>
          <CardTitle className="text-base font-bold flex items-center gap-2">
            <Film className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
            <span>Generated Replay Clips</span>
            <Badge variant="neutral" className="ml-1">
              {replays.length}
            </Badge>
          </CardTitle>
          <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-0.5">
            Exported MP4 video subclips with pre/post-roll padding and time-aligned 2D pitch radar overlays.
          </p>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-4">
        {/* Active Replay Inline Video Player Modal/Container */}
        {activeReplay && (
          <div className="bg-[var(--mp-color-neutral-gray900)] text-white rounded-lg p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileVideo className="w-4 h-4 text-[var(--mp-color-brand-primary)]" />
                <span className="font-mono text-xs font-semibold text-gray-200">
                  {activeReplay.replay_id}
                </span>
                <span className="text-xs text-gray-400">
                  ({activeReplay.event_id} • {activeReplay.team === 'team_a' ? 'Team A' : 'Team B'})
                </span>
              </div>
              <button
                onClick={() => setActivePlayingId(null)}
                className="text-gray-400 hover:text-white"
                title="Close video player"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="aspect-video bg-black rounded overflow-hidden flex items-center justify-center">
              {activeReplay.status === 'completed' ? (
                <video
                  key={activeReplay.replay_id}
                  controls
                  autoPlay
                  playsInline
                  className="w-full h-full object-contain"
                  src={api.getReplayVideoUrl(jobId, activeReplay.replay_id)}
                >
                  Your browser does not support the video tag.
                </video>
              ) : (
                <div className="text-center p-6 text-xs text-gray-400 space-y-2">
                  <Clock className="w-6 h-6 mx-auto animate-spin" />
                  <div>This clip is currently {activeReplay.status}...</div>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-300 pt-1 border-t border-gray-800">
              <div className="flex items-center gap-3">
                <span>
                  Bounds: {formatNumber(activeReplay.actual_start_seconds, 2)}s – {formatNumber(activeReplay.actual_end_seconds, 2)}s ({formatNumber(activeReplay.clip_duration_seconds, 1)}s)
                </span>
                <span>Size: {formatBytes(activeReplay.file_size_bytes)}</span>
                {getRadarBadge(activeReplay)}
              </div>

              <div className="flex items-center gap-2">
                <a
                  href={api.getReplayDownloadUrl(jobId, activeReplay.replay_id)}
                  download
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white/10 hover:bg-white/20 text-white text-xs font-medium transition-colors"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download MP4</span>
                </a>
              </div>
            </div>
          </div>
        )}

        {/* Replay Items List */}
        <div className="space-y-3">
          {replays.map((rep) => {
            const isPlaying = rep.replay_id === activePlayingId
            const isConfirmingDelete = confirmDeleteId === rep.replay_id
            const isDeleting = deletingId === rep.replay_id

            return (
              <div
                key={rep.replay_id}
                className={`p-3.5 rounded-lg border transition-all ${
                  isPlaying
                    ? 'border-[var(--mp-color-brand-primary)] bg-[var(--mp-color-brand-primary-light)]/15 shadow-sm'
                    : 'border-[var(--mp-border-color-default)] bg-white hover:border-[var(--mp-color-neutral-gray400)]'
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[var(--mp-color-neutral-gray600)]">
                        {rep.replay_id}
                      </span>
                      <Badge variant={getStatusBadgeVariant(rep.status)}>
                        {rep.status.toUpperCase()}
                      </Badge>
                      <Badge
                        variant={
                          rep.team === 'team_a' ? 'info' : rep.team === 'team_b' ? 'error' : 'neutral'
                        }
                      >
                        {rep.team === 'team_a' ? 'Team A' : rep.team === 'team_b' ? 'Team B' : 'Unknown Team'}
                      </Badge>
                      {getRadarBadge(rep)}
                    </div>

                    <div className="text-xs text-[var(--mp-color-neutral-gray600)] flex flex-wrap items-center gap-4 mt-1">
                      <span className="flex items-center gap-1 font-mono">
                        <Clock className="w-3.5 h-3.5 text-[var(--mp-color-neutral-gray400)]" />
                        Clip: {formatNumber(rep.actual_start_seconds, 2)}s – {formatNumber(rep.actual_end_seconds, 2)}s ({formatNumber(rep.clip_duration_seconds, 1)}s)
                      </span>
                      <span className="text-[var(--mp-color-neutral-gray400)]">
                        (Event: {formatNumber(rep.event_start_seconds, 1)}s – {formatNumber(rep.event_end_seconds, 1)}s, -{rep.pre_roll_seconds}s/+{rep.post_roll_seconds}s)
                      </span>
                      {rep.file_size_bytes > 0 && (
                        <span className="font-medium text-[var(--mp-color-neutral-gray700)]">
                          {formatBytes(rep.file_size_bytes)}
                        </span>
                      )}
                    </div>

                    {rep.error_message && (
                      <div className="text-xs text-red-700 bg-red-50 p-2 rounded mt-1 flex items-start gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 text-red-600 flex-shrink-0 mt-0.5" />
                        <span>{rep.error_message}</span>
                      </div>
                    )}
                    {rep.radar_notes && rep.radar_status === 'unavailable' && (
                      <div className="text-[11px] text-amber-700 mt-0.5">
                        {rep.radar_notes}
                      </div>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex items-center gap-2 self-end sm:self-center">
                    {rep.status === 'completed' && (
                      <>
                        <Button
                          size="sm"
                          variant={isPlaying ? 'primary' : 'outline'}
                          leftIcon={<Play className="w-3.5 h-3.5" />}
                          onClick={() => setActivePlayingId(isPlaying ? null : rep.replay_id)}
                        >
                          {isPlaying ? 'Playing' : 'Play Clip'}
                        </Button>

                        <a
                          href={api.getReplayDownloadUrl(jobId, rep.replay_id)}
                          download
                          className="inline-flex items-center justify-center font-medium transition-colors focus-visible:outline-none select-none text-xs px-2.5 py-1.5 gap-1.5 h-8 bg-white text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)] hover:bg-[var(--mp-color-neutral-gray50)] hover:text-[var(--mp-color-neutral-gray900)] rounded-[var(--mp-radius-control)]"
                          title="Download MP4"
                        >
                          <Download className="w-3.5 h-3.5" />
                          <span>Download</span>
                        </a>
                      </>
                    )}

                    {rep.status === 'failed' && onRetryReplay && (
                      <Button
                        size="sm"
                        variant="outline"
                        leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
                        onClick={() => onRetryReplay(rep.event_id, rep.has_radar_overlay)}
                      >
                        Retry
                      </Button>
                    )}

                    {isConfirmingDelete ? (
                      <div className="flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={isDeleting}
                          onClick={() => handleDelete(rep.replay_id)}
                        >
                          {isDeleting ? 'Deleting...' : 'Confirm'}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <button
                        onClick={() => setConfirmDeleteId(rep.replay_id)}
                        className="p-1.5 text-[var(--mp-color-neutral-gray400)] hover:text-red-600 rounded transition-colors"
                        title="Delete Replay"
                        aria-label={`Delete replay ${rep.replay_id}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      </CardContent>
    </Card>
  )
}
