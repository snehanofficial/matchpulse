import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Loader2 } from 'lucide-react'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
  isLoading?: boolean
  leftIcon?: ReactNode
  rightIcon?: ReactNode
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  isLoading = false,
  leftIcon,
  rightIcon,
  disabled,
  className = '',
  ...props
}: ButtonProps) {
  const baseStyles =
    'inline-flex items-center justify-center font-medium transition-colors focus-visible:outline-none disabled:opacity-50 disabled:cursor-not-allowed select-none'

  const sizeStyles = {
    sm: 'text-xs px-2.5 py-1.5 gap-1.5 h-8',
    md: 'text-sm px-4 py-2 gap-2 h-10',
    lg: 'text-base px-5 py-2.5 gap-2.5 h-11',
  }

  const variantStyles = {
    primary:
      'bg-[var(--mp-color-brand-primary)] text-white hover:bg-[var(--mp-color-brand-primaryHover)] active:bg-[var(--mp-color-brand-primaryActive)] focus-visible:ring-2 focus-visible:ring-[var(--mp-color-brand-primary)] focus-visible:ring-offset-2',
    secondary:
      'bg-[var(--mp-color-neutral-gray100)] text-[var(--mp-color-neutral-gray800)] hover:bg-[var(--mp-color-neutral-gray200)] focus-visible:ring-2 focus-visible:ring-[var(--mp-color-neutral-gray400)] focus-visible:ring-offset-2',
    outline:
      'bg-white text-[var(--mp-color-neutral-gray700)] border border-[var(--mp-border-color-default)] hover:bg-[var(--mp-color-neutral-gray50)] hover:text-[var(--mp-color-neutral-gray900)] focus-visible:ring-2 focus-visible:ring-[var(--mp-color-brand-primary)] focus-visible:ring-offset-2',
    danger:
      'bg-[var(--mp-color-semantic-error)] text-white hover:bg-red-700 active:bg-red-800 focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2',
    ghost:
      'bg-transparent text-[var(--mp-color-neutral-gray600)] hover:bg-[var(--mp-color-neutral-gray100)] hover:text-[var(--mp-color-neutral-gray900)] focus-visible:ring-2 focus-visible:ring-[var(--mp-color-neutral-gray400)]',
  }

  return (
    <button
      className={`${baseStyles} ${sizeStyles[size]} ${variantStyles[variant]} rounded-[var(--mp-radius-control)] ${className}`}
      disabled={disabled || isLoading}
      {...props}
    >
      {isLoading ? (
        <Loader2 className="w-4 h-4 animate-spin" />
      ) : (
        leftIcon && <span className="inline-flex shrink-0">{leftIcon}</span>
      )}
      <span>{children}</span>
      {!isLoading && rightIcon && <span className="inline-flex shrink-0">{rightIcon}</span>}
    </button>
  )
}
