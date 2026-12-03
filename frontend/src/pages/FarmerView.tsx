import { useEffect, useState } from 'react'
import { submitSingleVote, type AuthUser, type PlanResponse } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../utils/format'

interface FarmerViewProps {
  plan: PlanResponse | null
  authUser?: AuthUser | null
  onVoteSubmitted?: () => void
}

export function FarmerView({ plan, authUser = null, onVoteSubmitted }: FarmerViewProps) {
  const { lang, t } = useI18n()
  const [selectedId, setSelectedId] = useState<string>(authUser?.plot_id || 'A')
  const [ack, setAck] = useState<'there' | 'swap' | null>(null)
  const [voting, setVoting] = useState(false)
  const [voteMsg, setVoteMsg] = useState<string | null>(null)

  useEffect(() => {
    if (authUser?.role === 'farmer' && authUser.plot_id) {
      setSelectedId(authUser.plot_id)
    }
  }, [authUser?.farmer_id, authUser?.plot_id, authUser?.role])

  if (!plan) {
    return <div className="py-16 text-center text-muted">{t.common.loading}</div>
  }

  const quorum = plan.quorum ?? Math.floor(plan.plots.length / 2) + 1
  const plot = plan.plots.find((p) => p.id === selectedId) ?? plan.plots[0]
  const col = TIER_COLORS[plot.tier]
  const slotText =
    plot.slots.length > 0
      ? plot.slots.map(([a, b]) => `${formatMinutes(a)}–${formatMinutes(b)}`).join(' + ')
      : t.turns.noTurn

  const handleVote = async (vote: 'agree' | 'concern') => {
    setVoting(true)
    setVoteMsg(null)
    try {
      const res = await submitSingleVote(plan.id, { plot_id: plot.id, vote, concern: '' })
      setVoteMsg(`${res.agree_count}/${res.quorum}`)
      onVoteSubmitted?.()
    } catch (err) {
      setVoteMsg(err instanceof Error ? err.message : t.common.error)
    } finally {
      setVoting(false)
    }
  }

  return (
    <div className="mx-auto max-w-[430px] px-4 py-8">
      <div className="rounded-card border border-line bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <h1 className="font-display text-2xl font-bold text-ink">{t.farmerView.title}</h1>
          <span
            className={`rounded-pill px-3 py-1 text-xs font-semibold ${
              plan.status === 'confirmed'
                ? 'bg-tealwater text-white'
                : 'bg-turmeric/25 text-ink'
            }`}
          >
            {plan.status === 'confirmed'
              ? `${t.farmerView.confirmedStatus} (${plan.agree_count ?? quorum} / ${plan.plots.length})`
              : t.farmerView.draftStatus}
          </span>
        </div>

        <label className="mt-4 block text-xs font-semibold uppercase tracking-wide text-muted">
          {t.farmerView.selectFarmer}
        </label>
        <select
          value={plot.id}
          onChange={(e) => {
            setSelectedId(e.target.value)
            setAck(null)
          }}
          className="mt-1.5 min-h-[48px] w-full rounded-2xl border border-line bg-cardbg px-4 text-sm font-semibold text-ink"
        >
          {plan.plots.map((p) => (
            <option key={p.id} value={p.id}>
              {p.id} · {p.farmer} ({lang === 'en' ? p.crop_en : p.crop_kn})
            </option>
          ))}
        </select>

        {/* Big Turn Summary */}
        <div className="mt-5 rounded-2xl bg-forest p-5 text-offwhite">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wide opacity-80">
              {t.farmerView.yourTurn}
            </span>
            <span
              className="rounded-pill px-3 py-0.5 text-xs font-bold"
              style={{ backgroundColor: col.fill, color: col.fg }}
            >
              {t.tiers[plot.tier]}
            </span>
          </div>
          <div className="mt-2 font-display text-4xl font-extrabold">
            {formatLitres(plot.litres)} L
          </div>
          <div className="mt-1 text-lg font-semibold text-turmeric">{slotText}</div>
        </div>

        {/* Window Strip */}
        <div className="mt-5">
          <div className="text-xs font-semibold text-muted">{t.farmerView.windowStrip}</div>
          <div className="relative mt-2 h-6 w-full overflow-hidden rounded-full bg-cardbg border border-line">
            {plan.supply_summary.windows.map(([ws, we], i) => (
              <div
                key={i}
                className="absolute top-0 bottom-0 bg-tealwater/25"
                style={{
                  left: `${(ws / 1440) * 100}%`,
                  width: `${((we - ws) / 1440) * 100}%`,
                }}
              />
            ))}
            {plot.slots.map(([s, e], i) => (
              <div
                key={i}
                className="absolute top-0 bottom-0 rounded-full"
                style={{
                  left: `${(s / 1440) * 100}%`,
                  width: `${Math.max(1.5, ((e - s) / 1440) * 100)}%`,
                  backgroundColor: col.fill,
                }}
              />
            ))}
          </div>
          <div className="mt-1 flex justify-between text-[11px] text-muted">
            <span>00:00</span>
            <span>06:00</span>
            <span>12:00</span>
            <span>18:00</span>
            <span>24:00</span>
          </div>
        </div>

        {/* Why this turn */}
        <div className="mt-5 rounded-2xl bg-cardbg p-4 text-sm text-ink">
          <strong className="font-semibold">{t.turns.whyTitle}</strong>{' '}
          {lang === 'en' ? plot.reason_en : plot.reason_kn}
        </div>

        {/* Farmer confirmation buttons */}
        <div className="mt-5 flex flex-col gap-2.5">
          <button
            type="button"
            onClick={() => setAck('there')}
            className={`min-h-[48px] w-full rounded-pill px-5 text-sm font-semibold transition ${
              ack === 'there'
                ? 'bg-tealwater text-white'
                : 'bg-forest text-offwhite hover:opacity-95'
            }`}
          >
            {t.farmerView.illBeThere}
          </button>
          <button
            type="button"
            onClick={() => setAck('swap')}
            className={`min-h-[48px] w-full rounded-pill border px-5 text-sm font-semibold transition ${
              ack === 'swap'
                ? 'border-clayred bg-clayred text-white'
                : 'border-line bg-white text-ink hover:border-clayred'
            }`}
          >
            {t.farmerView.needSwap}
          </button>
        </div>

        {ack && (
          <p className="mt-3 text-center text-xs font-semibold text-tealwater">
            {ack === 'there' ? t.farmerView.ackThere : t.farmerView.ackSwap}
          </p>
        )}

        {/* Live Sabha Vote */}
        <div className="mt-5 border-t border-line pt-4">
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={voting}
              onClick={() => handleVote('agree')}
              className="min-h-[44px] rounded-pill bg-tealwater px-3 text-xs font-semibold text-white transition hover:opacity-95 disabled:opacity-60"
            >
              ✓ {t.addFarmer.voteAgree}
            </button>
            <button
              type="button"
              disabled={voting}
              onClick={() => handleVote('concern')}
              className="min-h-[44px] rounded-pill border border-clayred/40 bg-clayred/10 px-3 text-xs font-semibold text-clayred transition hover:bg-clayred/15 disabled:opacity-60"
            >
              ! {t.addFarmer.voteConcern}
            </button>
          </div>
          {voteMsg && (
            <p className="mt-2 text-center text-xs font-semibold text-forest">
              Sabha: {voteMsg}
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
