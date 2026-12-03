import { useState } from 'react'
import heroImg from '../assets/farmland-hero.jpg'
import { resetDemo, updateSettings, type AuthUser, type PlanResponse } from '../api/client'
import { NeedScoreBreakdown } from '../components/NeedScoreBreakdown'
import { OverviewStrip } from '../components/OverviewStrip'
import { SabhaLoop } from '../components/SabhaLoop'
import { ScenarioToggle, type ScenarioKey } from '../components/ScenarioToggle'
import { TopNav, type RouteKey } from '../components/TopNav'
import { TurnList } from '../components/TurnList'
import { WaterClock } from '../components/WaterClock'
import type { WsStatus } from '../hooks/useWebSocketSync'
import { useI18n } from '../i18n'
import { formatMinutes } from '../utils/format'

interface DashboardProps {
  route: RouteKey
  onNavigate: (r: RouteKey) => void
  plan: PlanResponse | null
  scenario: ScenarioKey
  replanning: boolean
  replanError: string | null
  onPickScenario: (sc: ScenarioKey) => void
  loading: boolean
  error: string | null
  onRetry: () => void
  wsStatus: WsStatus
  authUser: AuthUser | null
  onOpenAddFarmer: () => void
}

export function Dashboard({
  route,
  onNavigate,
  plan,
  scenario,
  replanning,
  replanError,
  onPickScenario,
  loading,
  error: loadError,
  onRetry,
  wsStatus,
  authUser,
  onOpenAddFarmer,
}: DashboardProps) {
  const { lang, t } = useI18n()
  const [resetting, setResetting] = useState(false)
  const [togglingShield, setTogglingShield] = useState(false)
  const [resetError, setResetError] = useState<string | null>(null)
  const [selectedPlotId, setSelectedPlotId] = useState<string>('A')

  const error = resetError ?? replanError ?? loadError

  const handleToggleShield = async () => {
    if (!plan) return
    setTogglingShield(true)
    setResetError(null)
    try {
      await updateSettings({ tail_end_shield: !plan.tail_end_shield })
      onRetry()
    } catch (err) {
      setResetError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setTogglingShield(false)
    }
  }

  const handleLifelinePct = async (pct: number) => {
    if (!plan) return
    setTogglingShield(true)
    setResetError(null)
    try {
      await updateSettings({ lifeline_pct: pct })
      onRetry()
    } catch (err) {
      setResetError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setTogglingShield(false)
    }
  }

  const handleReset = async () => {
    setResetting(true)
    setResetError(null)
    try {
      await resetDemo()
      onRetry()
    } catch (err) {
      setResetError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setResetting(false)
    }
  }

  const selectedPlot = plan?.plots.find((p) => p.id === selectedPlotId) ?? plan?.plots[0]

  return (
    <div className="min-h-screen bg-white text-ink">
      {/* Hero */}
      <section
        className="relative overflow-hidden rounded-b-[40px] bg-forest text-offwhite"
        style={{
          backgroundImage: `linear-gradient(90deg, rgba(10,32,22,0.92) 0%, rgba(10,32,22,0.72) 45%, rgba(10,32,22,0.2) 85%), linear-gradient(180deg, rgba(10,32,22,0.55), rgba(10,32,22,0) 35%), url(${heroImg})`,
          backgroundPosition: 'center 65%',
          backgroundSize: 'cover',
        }}
      >
        <TopNav route={route} onNavigate={onNavigate} onHero wsStatus={wsStatus} authUser={authUser} />

        <div className="mx-auto flex max-w-[1240px] flex-wrap items-end justify-between gap-8 px-4 pb-10 pt-10 sm:px-8 sm:pt-16">
          <div className="max-w-2xl">
            <h1 className="font-display text-4xl font-extrabold leading-[1.03] sm:text-6xl">
              {t.hero.title}
            </h1>
            <p className="mt-5 max-w-xl text-base text-offwhite/85 sm:text-lg">
              {t.hero.subtitle}
            </p>
          </div>

          <div className="flex flex-col items-start gap-2 sm:items-end">
            <ScenarioToggle
              scenario={scenario}
              disabled={replanning || !plan}
              onPick={onPickScenario}
              variant="hero"
            />
          </div>
        </div>

        <div
          aria-hidden="true"
          className="pointer-events-none select-none whitespace-nowrap pl-6 font-display text-[120px] font-extrabold leading-[0.8] text-offwhite/10 sm:text-[240px] lg:text-[300px]"
        >
          {t.brand}
        </div>
      </section>

      {/* Honesty / Sample data notice */}
      {route === 'dashboard' && <OverviewStrip plan={plan} onNavigate={onNavigate} />}

      <div className="mx-auto mt-6 max-w-[1240px] px-4 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-cardbg px-4 py-2.5 text-xs text-muted">
          <span>{t.honesty.sampleBanner}</span>
          <div className="flex flex-wrap items-center gap-3">
            {plan && (
              <span className="font-semibold text-ink">
                {t.honesty.weatherSource}: {plan.weather_source} ({plan.et0_today_mm} mm ET₀)
                {plan.weather_source !== 'live' && (
                  <span className="ml-1.5 rounded-pill bg-turmeric/25 px-2 py-0.5 text-[11px]">
                    {t.honesty.weatherFallback}
                  </span>
                )}
              </span>
            )}
            <button
              type="button"
              disabled={resetting}
              onClick={handleReset}
              className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-xs font-semibold text-forest transition hover:border-forest"
            >
              {resetting ? t.common.loading : t.honesty.resetDemo}
            </button>
          </div>
        </div>
      </div>

      {loading && (
        <div className="mx-auto max-w-[1240px] px-4 py-16 text-center text-muted sm:px-8">
          {t.common.loading}
        </div>
      )}

      {error && (
        <div className="mx-auto max-w-[1240px] px-4 py-12 text-center sm:px-8">
          <p className="font-semibold text-clayred">{error}</p>
          <button
            type="button"
            onClick={onRetry}
            className="mt-4 min-h-[44px] rounded-pill bg-forest px-6 text-sm font-semibold text-offwhite"
          >
            {t.common.retry}
          </button>
        </div>
      )}

      {plan && !loading && (
        <>
          {/* Stat tiles */}
          <section className="mx-auto grid max-w-[1240px] grid-cols-2 gap-4 px-4 pt-10 sm:px-8 lg:grid-cols-4">
            <div className="text-center">
              <div className="font-display text-4xl font-bold text-ink sm:text-5xl">
                {Math.round(plan.supply_summary.covered_pct)}%
              </div>
              <div className="mt-1 text-sm text-muted">{t.stats.covered}</div>
            </div>
            <div className="text-center">
              <div className="font-display text-4xl font-bold text-ink sm:text-5xl">
                {Math.round(plan.supply_summary.fairness_gap_pct)} pts
              </div>
              <div className="mt-1 text-sm text-muted">{t.stats.gap}</div>
            </div>
            <div className="text-center">
              <div className="font-display text-4xl font-bold text-ink sm:text-5xl">
                {plan.supply_summary.critical_served} / {plan.supply_summary.critical_total}
              </div>
              <div className="mt-1 text-sm text-muted">{t.stats.critical}</div>
            </div>
            <div className="text-center">
              <div className="font-display text-4xl font-bold text-ink sm:text-5xl">
                {plan.supply_summary.pump_hours} h
              </div>
              <div className="mt-1 text-sm text-muted">{t.stats.pump}</div>
            </div>
          </section>

          {/* Water Clock + Turn List */}
          <section id="clock" className="mx-auto max-w-[1240px] px-4 py-12 sm:px-8">
            <h2 className="text-center font-display text-3xl font-bold text-ink sm:text-4xl">
              {t.clock.title}
            </h2>
            <p className="mx-auto mt-3 max-w-xl text-center text-sm text-muted sm:text-base">
              {t.clock.subtitle}
            </p>
            <p role="status" className="mt-3 text-center text-sm font-semibold text-tealwater">
              {plan.replan_event
                ? `${t.hero.replannedAt} ${formatMinutes(plan.replan_event.at_time_min)} · ${
                    lang === 'en' ? plan.replan_event.cause_en : plan.replan_event.cause_kn
                  }`
                : t.hero.draftNote}
            </p>

            <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
              <button
                type="button"
                aria-pressed={Boolean(plan.tail_end_shield)}
                disabled={togglingShield}
                onClick={handleToggleShield}
                className={`min-h-[44px] rounded-pill px-5 text-xs font-semibold transition ${
                  plan.tail_end_shield
                    ? 'bg-tealwater text-white'
                    : 'border border-line bg-cardbg text-ink hover:border-forest'
                }`}
              >
                {t.turns.tailEndShield}:{' '}
                {plan.tail_end_shield ? t.turns.tailEndShieldOn : t.turns.tailEndShieldOff}
              </button>

              <div className="inline-flex flex-wrap items-center gap-1 rounded-pill border border-line bg-cardbg p-1">
                <span className="px-2 text-xs font-semibold text-muted">
                  {t.turns.lifelineLabel}:
                </span>
                {[0, 0.15, 0.25, 0.35].map((pct) => {
                  const active = Math.abs((plan.lifeline_pct ?? 0) - pct) < 1e-4
                  return (
                    <button
                      key={pct}
                      type="button"
                      aria-pressed={active}
                      disabled={togglingShield}
                      onClick={() => handleLifelinePct(pct)}
                      className={`min-h-[36px] rounded-pill px-3 text-xs font-semibold transition ${
                        active ? 'bg-forest text-offwhite' : 'text-ink hover:bg-white'
                      }`}
                    >
                      {Math.round(pct * 100)}%
                    </button>
                  )
                })}
              </div>

              {(!authUser || authUser.role === 'coordinator') && (
                <button
                  type="button"
                  onClick={onOpenAddFarmer}
                  className="min-h-[44px] rounded-pill bg-forest px-5 text-xs font-semibold text-offwhite transition hover:opacity-95"
                >
                  {t.addFarmer.btn}
                </button>
              )}

              <button
                type="button"
                onClick={() => onNavigate('field')}
                className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-xs font-semibold text-ink hover:border-forest"
              >
                {t.nav.field}
              </button>

              <button
                type="button"
                onClick={() => onNavigate('ledger')}
                className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-xs font-semibold text-ink hover:border-forest"
              >
                {t.nav.ledger}
              </button>

              {plan.tail_end_shield && (
                <span className="text-xs text-muted">{t.turns.tailEndNote}</span>
              )}
              {(plan.lifeline_pct ?? 0) > 0 && (
                <span className="text-xs text-muted">{t.turns.lifelineNote}</span>
              )}
            </div>

            <div className="mt-8 grid items-start gap-8 lg:grid-cols-12">
              <div className="min-w-0 lg:col-span-5">
                <WaterClock
                  windows={plan.supply_summary.windows}
                  plots={plan.plots}
                  totalLitres={plan.supply_summary.supply_L}
                  pumpHours={plan.supply_summary.pump_hours}
                  selectedPlotId={selectedPlotId}
                  onSelectPlot={setSelectedPlotId}
                />
              </div>

              <div className="min-w-0 lg:col-span-7">
                <TurnList
                  plots={plan.plots}
                  receipts={plan.receipts}
                  tailEndShield={Boolean(plan.tail_end_shield)}
                  selectedPlotId={selectedPlotId}
                  onSelectPlot={setSelectedPlotId}
                />
              </div>
            </div>

            {plan.receipts.length > 0 && (
              <div className="mt-8 rounded-card border border-line bg-cardbg p-6">
                <h3 className="font-display text-xl font-bold text-forest">
                  {t.turns.receiptsTitle} ({plan.receipts.length})
                </h3>
                <ul className="mt-3 space-y-2 text-sm text-ink">
                  {plan.receipts.map((r) => (
                    <li
                      key={r.plot}
                      className="rounded-xl border border-line bg-white px-4 py-2.5 font-medium"
                    >
                      {lang === 'en' ? r.text_en : r.text_kn}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {selectedPlot && (
              <div className="mt-8">
                <NeedScoreBreakdown plot={selectedPlot} weights={plan.weights} />
              </div>
            )}

            {/* Land Map Quick Card */}
            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-card border border-line bg-cardbg p-6">
              <div>
                <h3 className="font-display text-xl font-bold text-forest">
                  {t.map.openFromDash}
                </h3>
                <p className="mt-1 text-sm text-muted">{t.map.openFromDashSub}</p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('map')}
                className="min-h-[48px] rounded-pill bg-forest px-6 text-sm font-semibold text-offwhite transition hover:opacity-95"
              >
                {t.nav.map}
              </button>
            </div>
          </section>
        </>
      )}

      <SabhaLoop />
    </div>
  )
}
