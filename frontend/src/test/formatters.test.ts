import { describe, it, expect } from 'vitest'
import {
  formatBytes,
  formatDuration,
  formatDurationShort,
  formatNumber,
  formatPercentage,
  formatCoordinate,
} from '../lib/formatters'

describe('Formatters', () => {
  describe('formatBytes', () => {
    it('formats 0 bytes correctly', () => {
      expect(formatBytes(0)).toBe('0 B')
    })

    it('formats KB, MB, and GB', () => {
      expect(formatBytes(1024)).toBe('1 KB')
      expect(formatBytes(1024 * 1024 * 5)).toBe('5 MB')
      expect(formatBytes(1024 * 1024 * 1024 * 2.5)).toBe('2.5 GB')
    })
  })

  describe('formatDuration', () => {
    it('formats duration in mm:ss.ms', () => {
      expect(formatDuration(0)).toBe('00:00.0')
      expect(formatDuration(65.4)).toBe('01:05.4')
      expect(formatDuration(null)).toBe('—')
      expect(formatDuration(undefined)).toBe('—')
    })
  })

  describe('formatDurationShort', () => {
    it('formats short durations', () => {
      expect(formatDurationShort(25)).toBe('25s')
      expect(formatDurationShort(80)).toBe('1m 20s')
      expect(formatDurationShort(null)).toBe('—')
    })
  })

  describe('formatNumber', () => {
    it('formats numbers with locale separators', () => {
      expect(formatNumber(12500)).toBe('12,500')
      expect(formatNumber(0)).toBe('0')
      expect(formatNumber(null)).toBe('—')
    })
  })

  describe('formatPercentage', () => {
    it('formats normalized 0.0-1.0 and whole percentages', () => {
      expect(formatPercentage(0.852)).toBe('85.2%')
      expect(formatPercentage(100)).toBe('100.0%')
      expect(formatPercentage(null)).toBe('—')
    })
  })

  describe('formatCoordinate', () => {
    it('formats metric pitch coordinates', () => {
      expect(formatCoordinate(52.5)).toBe('52.5m')
      expect(formatCoordinate(null)).toBe('—')
    })
  })
})
