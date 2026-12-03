import type { LedgerPot, MapPlot, NeedBreakdown, PlotPlan } from '../../api/client'
import { useI18n } from '../../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../../utils/format'
import { NeedScoreBreakdown } from '../NeedScoreBreakdown'

interface PlotDetailPanelProps {
  mapPlot: MapPlot | null
  planPlot: PlotPlan | null
  pot: LedgerPot | null
  weights?: Record<keyof NeedBreakdown, number>
  onClose: () => void
}

export function PlotDetailPanel({
  mapPlot,
  planPlot,
  pot,
  weights,
  onClose,
}: PlotDetailPanelProps) {
  const { lang, t } = useI18n()

  if (!mapPlot || !planPlot) {
    return (
      <div className="rounded-card border border-line bg-white p-6 text-sm text-muted">
        {t.map.selectPrompt}
      </div>
    )
  }

  const col = TIER_COLORS[planPlot.tier]
  const slotText =
    planPlot.slots.length > 0
      ? planPlot.slots.map(([a, b]) => `${formatMinutes(a)}–${formatMinutes(b)}`).join(' + ')
      : t.turns.noTurn
  const reason = lang === 'en' ? planPlot.reason_en : planPlot.reason_kn
  const potPct = pot ? Math.round(pot.received_ratio * 100) : null

  return (
    <div className="rounded-card border border-line bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full font-display text-xl font-bold"
            style={{ backgroundColor: col.fill, color: col.fg }}
          >
            {mapPlot.id}
          </span>
          <div>
            <h2 className="font-display text-xl font-bold text-ink">{mapPlot.farmer}</h2>
            <p className="text-xs text-muted">
              {lang === 'en' ? mapPlot.crop_en : mapPlot.crop_kn} · {t.map.stageLabel}:{' '}
              {mapPlot.stage}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="min-h-[44px] min-w-[44px] rounded-full border border-line text-sm font-bold text-muted hover:text-ink md:hidden"
        >
          ✕
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        <span
          className="rounded-pill px-3 py-0.5 text-xs font-bold"
          style={{ backgroundColor: col.fill, color: col.fg }}
        >
          {t.tiers[planPlot.tier]} · {planPlot.need.toFixed(2)}
        </span>
        {mapPlot.far_from_borewell && (
          <span className="rounded-pill border border-line bg-cardbg px-3 py-0.5 text-xs font-semibold text-muted">
            {t.map.farChip}
          </span>
        )}
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl bg-cardbg p-3">
          <div className="text-muted">{t.map.areaLabel}</div>
          <div className="mt-0.5 font-display text-base font-bold text-ink">
            {mapPlot.area_acre} {t.map.acresUnit}
          </div>
        </div>
        <div className="rounded-xl bg-cardbg p-3">
          <div className="text-muted">{t.map.distanceLabel}</div>
          <div className="mt-0.5 font-display text-base font-bold text-ink">
            {mapPlot.distance_m !== null ? `${mapPlot.distance_m} m` : '—'}
          </div>
          {mapPlot.unmapped && (
            <div className="mt-0.5 text-[11px] font-semibold text-amber-700">
              {t.addFarmer.unmappedBadge}
            </div>
          )}
        </div>
        <div className="rounded-xl bg-cardbg p-3">
          <div className="text-muted">{t.map.allocatedLabel}</div>
          <div className="mt-0.5 font-display text-base font-bold text-ink">
            {formatLitres(planPlot.litres)} L
          </div>
        </div>
        <div className="rounded-xl bg-cardbg p-3">
          <div className="text-muted">{t.map.fairnessPot}</div>
          <div className="mt-0.5 font-display text-base font-bold text-ink">
            {potPct !== null ? `${potPct}%` : '—'}
          </div>
        </div>
      </div>

      <div className="mt-3 rounded-xl bg-cardbg px-3 py-2 text-xs">
        <span className="text-muted">{t.map.slotLabel}: </span>
        <span className="font-semibold text-ink">{slotText}</span>
      </div>

      <div className="mt-3 rounded-xl border border-line p-3 text-xs text-ink">
        <strong className="font-semibold">{t.turns.whyTitle}</strong> {reason}
      </div>

      <div className="mt-4">
        <NeedScoreBreakdown plot={planPlot} weights={weights} />
      </div>
    </div>
  )
}
