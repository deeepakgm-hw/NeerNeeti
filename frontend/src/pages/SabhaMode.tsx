import { useEffect, useState } from 'react'
import {
  confirmPlan,
  logDeliveries,
  type PlanResponse,
  type VoteEntry,
} from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../utils/format'

interface SabhaModeProps {
  plan: PlanResponse | null
  onPlanConfirmed: (updated: PlanResponse) => void
  onDeliveriesLogged: () => Promise<void>
}

type VoteState = 'none' | 'agree' | 'concern'

const NEXT_VOTE: Record<VoteState, VoteState> = {
  none: 'agree',
  agree: 'concern',
  concern: 'none',
}

export function SabhaMode({ plan, onPlanConfirmed, onDeliveriesLogged }: SabhaModeProps) {
  const { lang, t } = useI18n()
  const [votes, setVotes] = useState<Record<string, VoteState>>({})
  const [concerns, setConcerns] = useState<Record<string, string>>({})
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [deliveredMap, setDeliveredMap] = useState<Record<string, string>>({})
  const [logging, setLogging] = useState(false)
  const [deliverSaved, setDeliverSaved] = useState(false)

  useEffect(() => {
    if (!plan) return
    const initialVotes: Record<string, VoteState> = {}
    const initialConcerns: Record<string, string> = {}
    const initialDeliv: Record<string, string> = {}
    plan.plots.forEach((p) => {
      initialVotes[p.id] = 'none'
      initialConcerns[p.id] = ''
      initialDeliv[p.id] = String(Math.round(p.field_litres ?? p.litres))
    })
    plan.votes?.forEach((v) => {
      initialVotes[v.plot_id] = v.vote
      initialConcerns[v.plot_id] = v.concern || ''
    })
    setVotes(initialVotes)
    setConcerns(initialConcerns)
    setDeliveredMap(initialDeliv)
    setDeliverSaved(false)
  }, [plan?.id, plan?.votes])

  if (!plan) {
    return <div className="py-16 text-center text-muted">{t.common.loading}</div>
  }

  const quorum = plan.quorum ?? Math.floor(plan.plots.length / 2) + 1
  const agreeCount = plan.plots.filter((p) => votes[p.id] === 'agree').length
  const concernPlots = plan.plots.filter((p) => votes[p.id] === 'concern')
  const unlocked = agreeCount >= quorum

  const cycleVote = (pid: string) => {
    setVotes((prev) => ({
      ...prev,
      [pid]: NEXT_VOTE[prev[pid] ?? 'none'],
    }))
  }

  const handleConfirm = async () => {
    setConfirming(true)
    setError(null)
    try {
      const payload: VoteEntry[] = plan.plots.map((p) => ({
        plot_id: p.id,
        vote: votes[p.id] ?? 'none',
        concern: concerns[p.id] ?? '',
      }))
      const updated = await confirmPlan(plan.id, payload)
      onPlanConfirmed(updated)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setConfirming(false)
    }
  }

  const handleLogDeliveries = async () => {
    setLogging(true)
    setError(null)
    try {
      const items = plan.plots.map((p) => ({
        plot_id: p.id,
        requested_L: p.demand_L,
        allocated_L: p.litres,
        delivered_L: Math.max(0, Number(deliveredMap[p.id] ?? p.litres) || 0),
        note: 'sabha-confirmed',
      }))
      await logDeliveries(items)
      setDeliverSaved(true)
      await onDeliveriesLogged()
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setLogging(false)
    }
  }

  const renderLane = (title: string, winStart: number, winEnd: number) => {
    const segs: { id: string; farmer: string; s: number; e: number; fill: string; fg: string }[] = []
    plan.plots.forEach((p) => {
      const col = TIER_COLORS[p.tier]
      p.slots.forEach(([s, e]) => {
        const cs = Math.max(s, winStart)
        const ce = Math.min(e, winEnd)
        if (ce > cs) {
          segs.push({ id: p.id, farmer: p.farmer, s: cs, e: ce, fill: col.fill, fg: col.fg })
        }
      })
    })
    const total = winEnd - winStart

    return (
      <div className="rounded-2xl border border-offwhite/15 bg-white/5 p-4">
        <div className="mb-2 text-sm font-semibold text-offwhite/85">{title}</div>
        <div className="flex h-12 w-full overflow-hidden rounded-xl bg-black/30">
          {segs.map((seg, i) => (
            <div
              key={`${seg.id}-${i}`}
              title={`${seg.id} ${seg.farmer}: ${formatMinutes(seg.s)}–${formatMinutes(seg.e)}`}
              style={{
                width: `${((seg.e - seg.s) / total) * 100}%`,
                backgroundColor: seg.fill,
                color: seg.fg,
              }}
              className="flex items-center justify-center truncate border-r border-ink/40 px-1 font-display text-sm font-bold"
            >
              {seg.id} · {seg.farmer}
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-[calc(100vh-76px)] bg-ink py-10 text-offwhite">
      <div className="mx-auto max-w-[1240px] px-4 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-display text-4xl font-extrabold sm:text-5xl">
              {t.sabhaMode.title}
            </h1>
            <p className="mt-2 text-base text-offwhite/80">{t.sabhaMode.subtitle}</p>
          </div>
          {plan.status === 'confirmed' && (
            <span className="rounded-pill bg-tealwater px-5 py-2 font-display text-sm font-bold text-white">
              {t.sabhaMode.confirmedBadge} ({agreeCount} / {plan.plots.length})
            </span>
          )}
        </div>

        {/* Turn Lanes */}
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          {plan.supply_summary.windows.map(([ws, we], idx) => {
            const label = ws < 720 ? t.sabhaMode.morningLane : t.sabhaMode.eveningLane
            return (
              <div key={`${ws}-${we}-${idx}`}>
                {renderLane(`${label} (${formatMinutes(ws)}–${formatMinutes(we)})`, ws, we)}
              </div>
            )
          })}
        </div>

        {/* 6 Farmer Vote Buttons */}
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {plan.plots.map((p) => {
            const v = votes[p.id] ?? 'none'
            const style =
              v === 'agree'
                ? 'border-turmeric bg-turmeric text-ink'
                : v === 'concern'
                  ? 'border-clayred bg-clayred text-offwhite'
                  : 'border-offwhite/30 bg-transparent text-offwhite hover:border-offwhite/60'

            return (
              <div key={p.id} className="flex flex-col gap-2">
                <button
                  type="button"
                  aria-pressed={v !== 'none'}
                  onClick={() => cycleVote(p.id)}
                  className={`min-h-[72px] rounded-[20px] border-2 px-5 py-3 text-left transition ${style}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-display text-xl font-bold">
                      {p.id} · {p.farmer}
                    </span>
                    <span className="text-sm font-bold">{formatLitres(p.litres)} L</span>
                  </div>
                  <div className="mt-0.5 text-xs opacity-90">
                    {lang === 'en' ? p.crop_en : p.crop_kn} · {t.sabhaMode.states[v]}
                  </div>
                </button>

                {v === 'concern' && (
                  <input
                    type="text"
                    value={concerns[p.id] ?? ''}
                    onChange={(e) =>
                      setConcerns((prev) => ({ ...prev, [p.id]: e.target.value }))
                    }
                    placeholder={t.sabhaMode.concernPlaceholder}
                    className="min-h-[44px] rounded-xl border border-clayred/60 bg-white/10 px-3 text-sm text-offwhite placeholder:text-offwhite/50"
                  />
                )}
              </div>
            )
          })}
        </div>

        {/* Quorum + Confirm */}
        <div className="mt-8 flex flex-wrap items-center gap-4">
          <button
            type="button"
            disabled={!unlocked || confirming || plan.status === 'confirmed'}
            onClick={handleConfirm}
            className={`min-h-[52px] rounded-pill px-8 font-display text-base font-bold transition ${
              unlocked && plan.status !== 'confirmed'
                ? 'bg-turmeric text-ink hover:opacity-95'
                : 'cursor-not-allowed bg-white/15 text-offwhite/60'
            }`}
          >
            {plan.status === 'confirmed'
              ? t.sabhaMode.confirmedBadge
              : unlocked
                ? t.sabhaMode.confirmBtn
                : `${t.sabhaMode.waitingBtn} (${agreeCount}/${quorum})`}
          </button>

          <div className="text-sm text-offwhite/85">
            {t.sabhaMode.quorum}: {quorum} {t.sabhaMode.of} {plan.plots.length} {t.sabhaMode.agreeLabel}.{' '}
            <strong>
              ({agreeCount} / {plan.plots.length})
            </strong>
          </div>
        </div>

        <div className="mt-3 text-sm text-offwhite/75">
          {concernPlots.length > 0
            ? `${t.sabhaMode.concernLog}: ${concernPlots
                .map((p) => `${p.farmer}${concerns[p.id] ? ` (${concerns[p.id]})` : ''}`)
                .join(', ')}`
            : t.sabhaMode.noConcerns}
        </div>

        {error && <p className="mt-4 text-sm font-semibold text-turmeric">{error}</p>}

        {/* Deliver Step (opens once confirmed) */}
        {plan.status === 'confirmed' && (
          <div className="mt-10 rounded-card border border-offwhite/20 bg-white p-6 text-ink">
            <h2 className="font-display text-2xl font-bold text-forest">
              {t.sabhaMode.deliverTitle}
            </h2>
            <p className="mt-1 text-sm text-muted">{t.sabhaMode.deliverSub}</p>

            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {plan.plots.map((p) => (
                <div key={p.id} className="rounded-2xl border border-line bg-cardbg p-4">
                  <div className="font-semibold text-ink">
                    {p.id} · {p.farmer}
                  </div>
                  <div className="text-xs text-muted">
                    Planned: {formatLitres(p.litres)} L
                  </div>
                  <input
                    type="number"
                    min="0"
                    step="100"
                    value={deliveredMap[p.id] ?? ''}
                    onChange={(e) =>
                      setDeliveredMap((prev) => ({ ...prev, [p.id]: e.target.value }))
                    }
                    className="mt-2 min-h-[44px] w-full rounded-xl border border-line bg-white px-3 text-sm font-bold text-ink"
                  />
                </div>
              ))}
            </div>

            <button
              type="button"
              disabled={logging}
              onClick={handleLogDeliveries}
              className="mt-5 min-h-[48px] rounded-pill bg-forest px-7 text-sm font-semibold text-offwhite transition hover:opacity-95"
            >
              {logging ? t.common.loading : t.sabhaMode.logDeliveries}
            </button>

            {deliverSaved && (
              <p className="mt-3 text-sm font-semibold text-tealwater">
                {t.sabhaMode.deliverSaved}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
