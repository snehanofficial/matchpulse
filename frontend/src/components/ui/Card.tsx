import type { HTMLAttributes, ReactNode } from 'react'

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode
  className?: string
}

export function Card({ children, className = '', ...props }: CardProps) {
  return (
    <div
      className={`bg-[var(--mp-color-neutral-white)] border border-[var(--mp-border-color-default)] rounded-[var(--mp-radius-card)] shadow-[var(--mp-shadow-card)] overflow-hidden ${className}`}
      {...props}
    >
      {children}
    </div>
  )
}

export function CardHeader({
  children,
  className = '',
  action,
}: {
  children: ReactNode
  className?: string
  action?: ReactNode
}) {
  return (
    <div
      className={`px-5 py-4 border-b border-[var(--mp-border-color-default)] flex items-center justify-between gap-4 ${className}`}
    >
      <div>{children}</div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  )
}

export function CardTitle({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return (
    <h3
      className={`text-base font-semibold text-[var(--mp-color-neutral-gray900)] leading-tight ${className}`}
    >
      {children}
    </h3>
  )
}

export function CardDescription({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return (
    <p
      className={`text-xs text-[var(--mp-color-neutral-gray500)] mt-1 ${className}`}
    >
      {children}
    </p>
  )
}

export function CardContent({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return <div className={`p-5 ${className}`}>{children}</div>
}

export function CardFooter({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return (
    <div
      className={`px-5 py-3 border-t border-[var(--mp-border-color-default)] bg-[var(--mp-color-neutral-gray50)] flex items-center justify-between gap-4 ${className}`}
    >
      {children}
    </div>
  )
}
