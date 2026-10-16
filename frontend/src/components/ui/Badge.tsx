import type { ReactNode } from 'react'
import type { JobStatus, ObjectClass, TeamLabel, MappingStatus } from '../../types'

export interface BadgeProps {
  children?: ReactNode
  variant?: 'success' | 'warning' | 'error' | 'info' | 'neutral'
  status?: JobStatus
  team?: TeamLabel
  objectClass?: ObjectClass
  mappingStatus?: MappingStatus
  className?: string
}

export function Badge({
  children,
  variant,
  status,
  team,
  objectClass,
  mappingStatus,
  className = '',
}: BadgeProps) {
  let resolvedVariant = variant || 'neutral'
  let label = children

  if (status) {
    switch (status) {
      case 'completed':
        resolvedVariant = 'success'
        label = label || 'Completed'
        break
      case 'processing':
        resolvedVariant = 'info'
        label = label || 'Processing'
        break
      case 'queued':
        resolvedVariant = 'warning'
        label = label || 'Queued'
        break
      case 'failed':
        resolvedVariant = 'error'
        label = label || 'Failed'
        break
    }
  } else if (team) {
    switch (team) {
      case 'team_a':
        resolvedVariant = 'info'
        label = label || 'Team A'
        break
      case 'team_b':
        resolvedVariant = 'error'
        label = label || 'Team B'
        break
      default:
        resolvedVariant = 'neutral'
        label = label || 'Unknown'
        break
    }
  } else if (objectClass) {
    switch (objectClass) {
      case 'ball':
        resolvedVariant = 'warning'
        label = label || 'Ball'
        break
      case 'goalkeeper':
        resolvedVariant = 'info'
        label = label || 'Goalkeeper'
        break
      case 'player':
        resolvedVariant = 'success'
        label = label || 'Player'
        break
      case 'referee':
        resolvedVariant = 'neutral'
        label = label || 'Referee'
        break
      default:
        resolvedVariant = 'neutral'
        label = label || 'Unknown'
        break
    }
  } else if (mappingStatus) {
    switch (mappingStatus) {
      case 'mapped':
        resolvedVariant = 'success'
        label = label || 'Mapped'
        break
      case 'out_of_bounds':
        resolvedVariant = 'warning'
        label = label || 'Out of Bounds'
        break
      case 'invalid_calibration':
        resolvedVariant = 'error'
        label = label || 'Invalid Cal'
        break
      case 'unmapped':
      default:
        resolvedVariant = 'neutral'
        label = label || 'Unmapped'
        break
    }
  }

  const variantStyles = {
    success:
      'bg-[var(--mp-color-brand-primarySubtle)] text-[var(--mp-color-brand-primary)] border border-green-200',
    warning:
      'bg-amber-50 text-amber-800 border border-amber-200',
    error:
      'bg-red-50 text-[var(--mp-color-semantic-error)] border border-red-200',
    info:
      'bg-blue-50 text-[var(--mp-color-semantic-info)] border border-blue-200',
    neutral:
      'bg-[var(--mp-color-neutral-gray100)] text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)]',
  }

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded-full select-none ${variantStyles[resolvedVariant]} ${className}`}
    >
      {label}
    </span>
  )
}
