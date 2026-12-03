import type { PlotPlan, Receipt } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../utils/format'

interface TurnListProps {
  plots: PlotPlan[]
  receipts?: Receipt[]
  tailEndShield?: boolean
  selectedPlotId: string
  onSelectPlot: (id: string) => void
}

export function TurnList({
  plots,
  receipts = [],
  tailEndShield = false,
  selectedPlotId,
  onSelectPlot,
}: TurnListProps) {
  const { lang, t } = useI18n()
  const receiptByPlot = new Map(receipts.map((r) => [r.plot, r]))

  return (
    <div className="flex flex-col gap-3">
      {plots.map((p) => {
        const isOpen = p.id === selectedPlotId
        const col = TIER_COLORS[p.tier]
        const slotText =
          p.slots.length > 0
            ? p.slots.map(([a, b]) => `${formatMinutes(a)}–${formatMinutes(b)}`).join(' + ')
            : t.turns.noTurn
        const cropLabel = lang === 'en' ? `${p.crop_en} · ${p.crop_kn}` : `${p.crop_kn} · ${p.crop_en}`
        const reason = lang === 'en' ? p.reason_en : p.reason_kn

        return (
          <button
            key={p.id}
            type="button"
            aria-pressed={isOpen}
            onClick={() => onSelectPlot(p.id)}
            className={`flex min-h-[44px] w-full flex-col gap-2 rounded-[20px] border-2 p-4 text-left transition ${
              isOpen
                ? 'border-forest bg-white shadow-sm'
                : 'border-transparent bg-cardbg hover:border-line'
            }`}
          >
            <div className="flex w-full items-center gap-3.5">
              <span
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full font-display text-xl font-bold"
                style={{ backgroundColor: col.fill, color: col.fg }}
              >
                {p.id}
              </span>
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold text-ink">
                  {p.farmer} · <span className="font-medium text-muted">{cropLabel}</span>
                </div>
                <div className="text-xs text-muted">
                  {t.turns.needScore} {p.need.toFixed(2)} · {t.tiers[p.tier]} · {slotText}
                </div>
              </div>
              <div className="whitespace-nowrap font-display text-xl font-bold text-ink">
                {formatLitres(p.litres)} L
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {p.nudge >= 0.005 && (
                <span className="inline-flex self-start rounded-pill bg-turmeric/20 px-3 py-0.5 text-xs font-semibold text-ink">
                  {t.turns.nudgeBadge} +{p.nudge.toFixed(2)}
                </span>
              )}
              {receiptByPlot.has(p.id) && (
                <span className="inline-flex self-start rounded-pill bg-forest px-3 py-0.5 text-xs font-semibold text-offwhite">
                  {t.turns.changedBadge}: {formatLitres(receiptByPlot.get(p.id)!.before_L)} L →{' '}
                  {formatLitres(receiptByPlot.get(p.id)!.after_L)} L
                </span>
              )}
              {tailEndShield && p.field_litres !== undefined && (p.conveyance_loss_L ?? 0) > 0 && (
                <span className="inline-flex self-start rounded-pill border border-tealwater/30 bg-tealwater/10 px-3 py-0.5 text-xs font-semibold text-tealwater">
                  {t.turns.atField}: {formatLitres(p.field_litres)} L (−{formatLitres(p.conveyance_loss_L ?? 0)} L)
                </span>
              )}
              {p.is_perennial && (p.lifeline_min_L ?? 0) > 0 && (
                <span className="inline-flex self-start rounded-pill border border-forest/30 bg-forest/10 px-3 py-0.5 text-xs font-semibold text-forest">
                  {t.turns.lifelineChip}
                </span>
              )}
            </div>

            {isOpen && (
              <div className="w-full border-t border-dashed border-line pt-2.5 text-sm text-ink">
                <p>
                  <strong className="font-semibold">{t.turns.whyTitle}</strong> {reason}
                </p>
                <p className="mt-1 text-xs text-muted">
                  {t.turns.confidence}: {p.confidence}
                </p>
              </div>
            )}
          </button>
        )
      })}
    </div>
  )
}
