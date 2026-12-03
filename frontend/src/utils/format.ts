import type { PlotPlan } from '../api/client'

export const TIER_COLORS: Record<PlotPlan['tier'], { fill: string; fg: string }> = {
  Critical: { fill: '#B8402A', fg: '#FFFFFF' },
  High: { fill: '#E8B33A', fg: '#0F1A14' },
  Medium: { fill: '#0B6E79', fg: '#FFFFFF' },
  Low: { fill: '#7F9A8C', fg: '#0F1A14' },
}

export function formatMinutes(min: number): string {
  const r = Math.round(min)
  const hh = String(Math.floor(r / 60) % 24).padStart(2, '0')
  const mm = String(r % 60).padStart(2, '0')
  return `${hh}:${mm}`
}

export function formatLitres(n: number): string {
  return Math.round(n).toLocaleString('en-IN')
}
