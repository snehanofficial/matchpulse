import { useState, useRef } from 'react'
import { Download, AlertTriangle, Loader2 } from 'lucide-react'
import { Button } from '../ui/Button'
import type { VideoMetadata } from '../../types'
import { formatDuration } from '../../lib/formatters'

interface VideoPlayerProps {
  src: string
  jobId: string
  metadata?: VideoMetadata | null
  className?: string
}

export function VideoPlayer({
  src,
  jobId,
  metadata,
  className = '',
}: VideoPlayerProps) {
  const [isLoading, setIsLoading] = useState(true)
  const [hasError, setHasError] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)

  const handleDownload = () => {
    const a = document.createElement('a')
    a.href = src
    a.download = `matchpulse_${jobId}_annotated.mp4`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }

  return (
    <div
      className={`bg-white border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] overflow-hidden shadow-[var(--mp-shadow-card)] ${className}`}
    >
      <div className="relative aspect-video bg-black flex items-center justify-center">
        {isLoading && !hasError && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/60 z-10 text-white gap-2">
            <Loader2 className="w-6 h-6 animate-spin text-[var(--mp-color-brand-primary)]" />
            <span className="text-xs">Buffering annotated video...</span>
          </div>
        )}

        {hasError ? (
          <div className="flex flex-col items-center justify-center p-6 text-center text-white">
            <AlertTriangle className="w-8 h-8 text-[var(--mp-color-semantic-error)] mb-2" />
            <p className="text-sm font-semibold">Video Playback Failed</p>
            <p className="text-xs text-[var(--mp-color-neutral-gray400)] max-w-sm mt-1 mb-4">
              Unable to decode or stream the annotated video. Ensure the video file has been finalized.
            </p>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setHasError(false)
                setIsLoading(true)
                if (videoRef.current) {
                  videoRef.current.load()
                }
              }}
            >
              Retry Playback
            </Button>
          </div>
        ) : (
          <video
            ref={videoRef}
            controls
            playsInline
            preload="metadata"
            onLoadedMetadata={() => setIsLoading(false)}
            onLoadedData={() => setIsLoading(false)}
            onCanPlay={() => setIsLoading(false)}
            onPlay={() => setIsLoading(false)}
            onError={() => {
              setIsLoading(false)
              setHasError(true)
            }}
            className="w-full h-full object-contain"
          >
            <source src={src} type="video/mp4" />
            Your browser does not support HTML5 video playback.
          </video>
        )}
      </div>

      {/* Video Controls & Metadata Bar */}
      <div className="px-4 py-3 bg-[var(--mp-color-neutral-gray50)] border-t border-[var(--mp-border-color-default)] flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-4 text-[var(--mp-color-neutral-gray600)]">
          {metadata && (
            <>
              <span>
                Resolution:{' '}
                <strong className="text-[var(--mp-color-neutral-gray900)]">
                  {metadata.width} × {metadata.height}
                </strong>
              </span>
              <span>
                Framerate:{' '}
                <strong className="text-[var(--mp-color-neutral-gray900)]">
                  {metadata.fps} fps
                </strong>
              </span>
              {metadata.duration_seconds && (
                <span>
                  Duration:{' '}
                  <strong className="text-[var(--mp-color-neutral-gray900)]">
                    {formatDuration(metadata.duration_seconds)}
                  </strong>
                </span>
              )}
            </>
          )}
        </div>

        <Button
          size="sm"
          variant="outline"
          leftIcon={<Download className="w-3.5 h-3.5" />}
          onClick={handleDownload}
        >
          Download Annotated Video
        </Button>
      </div>
    </div>
  )
}
