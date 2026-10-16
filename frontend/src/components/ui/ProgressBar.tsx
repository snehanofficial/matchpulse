interface ProgressBarProps {
  progress: number
  stage?: string
  showPercentage?: boolean
  status?: 'queued' | 'processing' | 'completed' | 'failed'
  className?: string
}

export function ProgressBar({
  progress,
  stage,
  showPercentage = true,
  status = 'processing',
  className = '',
}: ProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(progress)))

  const barColor =
    status === 'failed'
      ? 'bg-[var(--mp-color-semantic-error)]'
      : status === 'completed'
      ? 'bg-[var(--mp-color-semantic-success)]'
      : 'bg-[var(--mp-color-brand-primary)]'

  const formattedStage = stage ? stage.replace(/_/g, ' ') : ''

  return (
    <div className={`w-full ${className}`}>
      {(stage || showPercentage) && (
        <div className="flex justify-between items-center text-xs text-[var(--mp-color-neutral-gray600)] mb-1.5 font-medium">
          <span className="capitalize">{formattedStage}</span>
          {showPercentage && <span>{clamped}%</span>}
        </div>
      )}
      <div
        className="w-full bg-[var(--mp-color-neutral-gray200)] rounded-full h-2 overflow-hidden"
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className={`h-full transition-all duration-300 ease-out ${barColor}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  )
}
