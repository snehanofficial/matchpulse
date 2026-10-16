import { Loader2 } from 'lucide-react'

export interface LoadingStateProps {
  title?: string
  message?: string
  className?: string
}

export function LoadingState({
  title = 'Loading...',
  message,
  className = '',
}: LoadingStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center p-8 text-center ${className}`}
      role="status"
    >
      <Loader2 className="w-8 h-8 text-[var(--mp-color-brand-primary)] animate-spin mb-3" />
      <h4 className="text-sm font-medium text-[var(--mp-color-neutral-gray800)]">
        {title}
      </h4>
      {message && (
        <p className="text-xs text-[var(--mp-color-neutral-gray500)] mt-1 max-w-sm">
          {message}
        </p>
      )}
    </div>
  )
}
