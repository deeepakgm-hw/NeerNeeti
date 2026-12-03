import type { PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS } from '../utils/format'

interface NeedScoreBreakdownProps {
  plot: PlotPlan
}

const FACTOR_META: { key: keyof PlotPlan['breakdown']; weightPct: number }[] = [
  { key: 'M', weightPct: 30 },
  { key: 'G', weightPct: 25 },
  { key: 'C', weightPct: 20 },
  { key: 'R', weightPct: 15 },
  { key: 'T', weightPct: 10 },
]

export function NeedScoreBreakdown({ plot }: NeedScoreBreakdownProps) {
  const { lang, t } = useI18n()
  const col = TIER_COLORS[plot.tier]
  const cropName = lang === 'en' ? plot.crop_en : plot.crop_kn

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
        {FACTOR_META.map(({ key, weightPct }) => {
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
