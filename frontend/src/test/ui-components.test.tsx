import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { ProgressBar } from '../components/ui/ProgressBar'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'

describe('UI Components', () => {
  describe('Button', () => {
    it('renders text and responds to click', () => {
      const handleClick = vi.fn()
      render(<Button onClick={handleClick}>Click Me</Button>)
      const btn = screen.getByRole('button', { name: /click me/i })
      expect(btn).toBeTruthy()
      fireEvent.click(btn)
      expect(handleClick).toHaveBeenCalledTimes(1)
    })

    it('disables button when loading or disabled', () => {
      render(<Button isLoading>Submit</Button>)
      const btn = screen.getByRole('button')
      expect(btn.hasAttribute('disabled')).toBe(true)
    })
  })

  describe('Badge', () => {
    it('renders status badges with appropriate text and colors', () => {
      const { rerender } = render(<Badge status="completed" />)
      expect(screen.getByText('Completed')).toBeTruthy()

      rerender(<Badge status="queued" />)
      expect(screen.getByText('Queued')).toBeTruthy()

      rerender(<Badge status="failed" />)
      expect(screen.getByText('Failed')).toBeTruthy()

      rerender(<Badge status="processing" />)
      expect(screen.getByText('Processing')).toBeTruthy()
    })

    it('renders team badges paired with clear text labels', () => {
      const { rerender } = render(<Badge team="team_a" />)
      expect(screen.getByText('Team A')).toBeTruthy()

      rerender(<Badge team="team_b" />)
      expect(screen.getByText('Team B')).toBeTruthy()
    })

    it('renders object class and mapping status badges', () => {
      const { rerender } = render(<Badge objectClass="ball" />)
      expect(screen.getByText('Ball')).toBeTruthy()

      rerender(<Badge mappingStatus="mapped" />)
      expect(screen.getByText('Mapped')).toBeTruthy()

      rerender(<Badge mappingStatus="unmapped" />)
      expect(screen.getByText('Unmapped')).toBeTruthy()
    })
  })

  describe('ProgressBar', () => {
    it('renders progress percentage and stage', () => {
      render(<ProgressBar progress={65} stage="team_warmup" />)
      expect(screen.getByText('65%')).toBeTruthy()
      expect(screen.getByText('team warmup')).toBeTruthy()
      const bar = screen.getByRole('progressbar')
      expect(bar.getAttribute('aria-valuenow')).toBe('65')
    })
  })

  describe('EmptyState & ErrorState', () => {
    it('renders EmptyState with title, description and action', () => {
      render(
        <EmptyState
          title="No items found"
          description="Try creating one"
          action={<button>Add Item</button>}
        />
      )
      expect(screen.getByText('No items found')).toBeTruthy()
      expect(screen.getByText('Try creating one')).toBeTruthy()
      expect(screen.getByText('Add Item')).toBeTruthy()
    })

    it('renders ErrorState with alert role and retry action', () => {
      const handleRetry = vi.fn()
      render(
        <ErrorState
          title="Network Error"
          message="Connection failed"
          onRetry={handleRetry}
        />
      )
      expect(screen.getByRole('alert')).toBeTruthy()
      expect(screen.getByText('Network Error')).toBeTruthy()
      expect(screen.getByText('Connection failed')).toBeTruthy()
      fireEvent.click(screen.getByText('Try again'))
      expect(handleRetry).toHaveBeenCalledTimes(1)
    })
  })
})
