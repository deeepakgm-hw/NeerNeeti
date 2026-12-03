import type { NeedBreakdown, PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS } from '../utils/format'

interface NeedScoreBreakdownProps {
  plot: PlotPlan
  weights?: Record<keyof NeedBreakdown, number>
}

const DEFAULT_WEIGHTS: Record<keyof NeedBreakdown, number> = {
  M: 0.3,
  G: 0.25,
  C: 0.2,
  R: 0.15,
  T: 0.1,
}

const FACTOR_KEYS: (keyof NeedBreakdown)[] = ['M', 'G', 'C', 'R', 'T']

export function NeedScoreBreakdown({ plot, weights }: NeedScoreBreakdownProps) {
  const { lang, t } = useI18n()
  const col = TIER_COLORS[plot.tier]
  const cropName = lang === 'en' ? plot.crop_en : plot.crop_kn
  const activeWeights = weights ?? DEFAULT_WEIGHTS

  return (
    <div className="rounded-card border border-line bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-display text-2xl font-bold text-ink">
            {t.breakdown.title} · {plot.id} ({plot.farmer})
          </h3>
          <p className="text-sm text-muted">
            {cropName} · {t.breakdown.subtitle}
          </p>
        </div>
        <span
          className="rounded-pill px-4 py-1.5 font-display text-sm font-bold"
          style={{ backgroundColor: col.fill, color: col.fg }}
        >
          {plot.need.toFixed(2)} · {t.tiers[plot.tier]}
        </span>
      </div>

      <div className="mt-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        {FACTOR_KEYS.map((key) => {
          const weightPct = Math.round((activeWeights[key] ?? 0) * 100)
          const val = plot.breakdown[key]
          const pct = Math.round(val * 100)
          return (
            <div key={key} className="rounded-2xl bg-cardbg p-3.5">
              <div className="flex items-baseline justify-between text-xs font-semibold text-muted">
                <span>
                  {key} ({weightPct}%)
                </span>
                <span className="font-display text-sm font-bold text-ink">{val.toFixed(2)}</span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-line">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${pct}%`, backgroundColor: col.fill }}
                />
              </div>
              <p className="mt-2 text-xs text-muted">{t.breakdown.factors[key]}</p>
            </div>
          )
        })}
      </div>

      <p className="mt-4 text-xs text-muted">{t.breakdown.illustrativeNote}</p>
    </div>
  )
}
