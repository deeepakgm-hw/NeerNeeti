import { useRef } from 'react'
import nnLogo from '../assets/nn-logo.png'
import type { PlanResponse } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../utils/format'

interface ShareCardProps {
  plan: PlanResponse | null
}

export function ShareCard({ plan }: ShareCardProps) {
  const { t } = useI18n()
  const cardRef = useRef<HTMLDivElement>(null)

  if (!plan) {
    return <div className="py-16 text-center text-muted">{t.common.loading}</div>
  }

  const downloadPng = () => {
    const canvas = document.createElement('canvas')
    const width = 900
    const height = 740
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    // Background
    ctx.fillStyle = '#F4F7F1'
    ctx.fillRect(0, 0, width, height)

    // Header band
    ctx.fillStyle = '#123D2B'
    ctx.fillRect(0, 0, width, 128)
    ctx.fillStyle = '#F4F7F1'
    ctx.font = 'bold 34px "Bricolage Grotesque", sans-serif'
    ctx.fillText('NeerNeeti · ನೀರುನೀತಿ', 36, 58)
    ctx.font = '18px Inter, "Noto Sans Kannada", sans-serif'
    ctx.fillStyle = '#DDE3DA'
    ctx.fillText(
      `Plan #${plan.id} (${plan.status.toUpperCase()}) · ${formatLitres(plan.supply_summary.supply_L)} L · ${plan.supply_summary.pump_hours} h`,
      36,
      96,
    )

    // Rows
    let y = 164
    plan.plots.forEach((p) => {
      const col = TIER_COLORS[p.tier]
      ctx.fillStyle = '#FFFFFF'
      ctx.fillRect(36, y, width - 72, 76)
      ctx.strokeStyle = '#DDE3DA'
      ctx.strokeRect(36, y, width - 72, 76)

      // Tier pill
      ctx.fillStyle = col.fill
      ctx.beginPath()
      ctx.arc(74, y + 38, 22, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = col.fg
      ctx.font = 'bold 20px sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(p.id, 74, y + 45)

      ctx.textAlign = 'left'
      ctx.fillStyle = '#0F1A14'
      ctx.font = 'bold 20px sans-serif'
      ctx.fillText(`${p.farmer} · ${p.crop_en} (${p.crop_kn})`, 114, y + 33)

      const slots =
        p.slots.length > 0
          ? p.slots.map(([a, b]) => `${formatMinutes(a)}–${formatMinutes(b)}`).join(' + ')
          : 'No turn'
      ctx.fillStyle = '#4B5A52'
      ctx.font = '16px sans-serif'
      ctx.fillText(`${slots} · ${p.tier}`, 114, y + 58)

      ctx.textAlign = 'right'
      ctx.fillStyle = '#0F1A14'
      ctx.font = 'bold 22px sans-serif'
      ctx.fillText(`${formatLitres(p.litres)} L`, width - 56, y + 45)
      ctx.textAlign = 'left'

      y += 86
    })

    // Footer disclaimer
    ctx.fillStyle = '#4B5A52'
    ctx.font = '14px sans-serif'
    ctx.fillText(t.shareCard.disclaimer, 36, height - 24)

    const link = document.createElement('a')
    link.download = `neerneeti-plan-${plan.id}.png`
    link.href = canvas.toDataURL('image/png')
    link.click()
  }

  return (
    <div className="mx-auto max-w-[720px] px-4 py-8 sm:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-bold text-ink">{t.shareCard.title}</h1>
          <p className="mt-1 text-sm text-muted">{t.shareCard.subtitle}</p>
        </div>
        <button
          type="button"
          onClick={downloadPng}
          className="min-h-[48px] rounded-pill bg-forest px-6 text-sm font-semibold text-offwhite transition hover:opacity-95"
        >
          {t.shareCard.downloadPng}
        </button>
      </div>

      {/* Printable / Screenshot-friendly Bilingual Card */}
      <div
        ref={cardRef}
        className="mt-6 overflow-hidden rounded-card border border-line bg-offwhite shadow-sm"
      >
        <div className="bg-forest px-6 py-5 text-offwhite">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 font-display text-2xl font-bold">
              <img src={nnLogo} alt="NN" className="h-8 w-8 rounded-lg border border-white/20 object-cover" />
              <span>
                NeerNeeti · <span className="font-kn">ನೀರುನೀತಿ</span>
              </span>
            </div>
            <span className="rounded-pill bg-white/15 px-3 py-1 text-xs font-semibold uppercase">
              #{plan.id} · {plan.status}
            </span>
          </div>
          <p className="mt-1 text-sm text-offwhite/85">
            {formatLitres(plan.supply_summary.supply_L)} L · {plan.supply_summary.pump_hours} h
          </p>
        </div>

        <div className="space-y-2.5 p-5">
          {plan.plots.map((p) => {
            const col = TIER_COLORS[p.tier]
            const slots =
              p.slots.length > 0
                ? p.slots.map(([a, b]) => `${formatMinutes(a)}–${formatMinutes(b)}`).join(' + ')
                : t.turns.noTurn
            return (
              <div
                key={p.id}
                className="flex items-center gap-3.5 rounded-2xl border border-line bg-white px-4 py-3"
              >
                <span
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full font-display text-lg font-bold"
                  style={{ backgroundColor: col.fill, color: col.fg }}
                >
                  {p.id}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="font-semibold text-ink">
                    {p.farmer} · {p.crop_en} <span className="font-kn text-muted">({p.crop_kn})</span>
                  </div>
                  <div className="text-xs text-muted">
                    {slots} · {t.tiers[p.tier]}
                  </div>
                </div>
                <div className="font-display text-lg font-bold text-ink">
                  {formatLitres(p.litres)} L
                </div>
              </div>
            )
          })}
        </div>

        <div className="border-t border-line bg-cardbg px-6 py-3 text-xs text-muted">
          {t.shareCard.disclaimer}
        </div>
      </div>
    </div>
  )
}
