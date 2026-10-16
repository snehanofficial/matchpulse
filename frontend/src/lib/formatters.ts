/**
 * Clean data formatting helpers for MatchPulse football workstation.
 */

export function formatBytes(bytes: number, decimals = 1): string {
  if (bytes === 0) return '0 B'
  const k = 1024
  const dm = decimals < 0 ? 0 : decimals
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || isNaN(seconds)) return '—'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  const ms = Math.floor((seconds % 1) * 10)
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${ms}`
}

export function formatDurationShort(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || isNaN(seconds)) return '—'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  if (mins === 0) return `${secs}s`
  return `${mins}m ${secs}s`
}

export function formatNumber(num: number | null | undefined, decimals?: number): string {
  if (num === null || num === undefined || isNaN(num)) return '—'
  if (decimals !== undefined) {
    return num.toFixed(decimals)
  }
  return new Intl.NumberFormat().format(num)
}

export function formatPercentage(val: number | null | undefined, decimals = 1): string {
  if (val === null || val === undefined || isNaN(val)) return '—'
  // Handle both 0.85 (85%) and 85 directly
  const pct = val <= 1.0 && val >= 0 ? val * 100 : val
  return `${pct.toFixed(decimals)}%`
}

export function formatCoordinate(val: number | null | undefined, unit = 'm'): string {
  if (val === null || val === undefined || isNaN(val)) return '—'
  return `${val.toFixed(1)}${unit}`
}

export function formatDate(isoString: string): string {
  try {
    const d = new Date(isoString)
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return isoString
  }
}
