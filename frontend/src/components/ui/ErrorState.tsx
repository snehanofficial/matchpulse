import type { ReactNode } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Button } from './Button'

export interface ErrorStateProps {
  title?: string
  message: string
  onRetry?: () => void
  retryLabel?: string
  action?: ReactNode
  className?: string
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
  retryLabel = 'Try again',
  action,
  className = '',
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={`flex flex-col items-center justify-center p-8 text-center bg-red-50/50 border border-red-200 rounded-[var(--mp-radius-card)] ${className}`}
    >
      <div className="w-12 h-12 mb-3 rounded-full bg-red-100 flex items-center justify-center text-[var(--mp-color-semantic-error)]">
        <AlertTriangle className="w-6 h-6" />
      </div>
      <h4 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)] mb-1">
        {title}
      </h4>
      <p className="text-xs text-[var(--mp-color-neutral-gray600)] max-w-md mb-4 break-words">
        {message}
      </p>
      <div className="flex items-center gap-3">
        {onRetry && (
          <Button
            size="sm"
            variant="outline"
            leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            onClick={onRetry}
          >
            {retryLabel}
          </Button>
        )}
        {action}
      </div>
    </div>
  )
}
