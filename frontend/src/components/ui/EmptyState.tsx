import type { ReactNode } from 'react'
import { FolderOpen } from 'lucide-react'

export interface EmptyStateProps {
  icon?: ReactNode
  title: string
  description?: string
  action?: ReactNode
  className?: string
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className = '',
}: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center justify-center p-8 text-center bg-white border border-dashed border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] ${className}`}
    >
      <div className="w-12 h-12 mb-3 rounded-full bg-[var(--mp-color-neutral-gray100)] flex items-center justify-center text-[var(--mp-color-neutral-gray500)]">
        {icon || <FolderOpen className="w-6 h-6" />}
      </div>
      <h4 className="text-sm font-semibold text-[var(--mp-color-neutral-gray900)] mb-1">
        {title}
      </h4>
      {description && (
        <p className="text-xs text-[var(--mp-color-neutral-gray500)] max-w-sm mb-4">
          {description}
        </p>
      )}
      {action && <div>{action}</div>}
    </div>
  )
}
