import { useEffect, useState } from 'react'
import heroImg from '../assets/2e3b901b0c8f32292eba9e42c31f152b.jpg'
import { createPlan, replanPlan, type PlanResponse } from '../api/client'
import { NeedScoreBreakdown } from '../components/NeedScoreBreakdown'
import { SabhaLoop } from '../components/SabhaLoop'
import { TopNav, type RouteKey } from '../components/TopNav'
import { TurnList } from '../components/TurnList'
import { WaterClock } from '../components/WaterClock'
import { useI18n } from '../i18n'
import { formatMinutes } from '../utils/format'

interface DashboardProps {
  route: RouteKey
  onNavigate: (r: RouteKey) => void
}

export function Dashboard({ route, onNavigate }: DashboardProps) {
  const { lang, t } = useI18n()
  const [basePlan, setBasePlan] = useState<PlanResponse | null>(null)
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [replanning, setReplanning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedPlotId, setSelectedPlotId] = useState<string>('A')
  const [scenario, setScenario] = useState<'normal' | 'shortage' | 'cut'>('normal')

  const loadPlan = () => {
    setLoading(true)
    setError(null)
    createPlan(14)
      .then((data) => {
        setBasePlan(data)
        setPlan(data)
        setScenario('normal')
        if (data.plots.length > 0) {
          setSelectedPlotId(data.plots[0].id)
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : t.common.error))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadPlan()
  }, [])

  const pickScenario = async (sc: 'normal' | 'shortage' | 'cut') => {
    setScenario(sc)
    if (!basePlan) return
    if (sc === 'normal') {
      setPlan(basePlan)
      return
    }
    setReplanning(true)
    setError(null)
    try {
      const nextPlan =
        sc === 'shortage'
          ? await replanPlan(basePlan.id, {
              type: 'shortage',
              params: { pct: 0.3 },
              at_time_min: 485,
            })
          : await replanPlan(basePlan.id, {
              type: 'power_cut',
              params: { cut_start_min: 485, cut_end_min: 510 },
              at_time_min: 485,
            })
      setPlan(nextPlan)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setReplanning(false)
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
        <TopNav route={route} onNavigate={onNavigate} onHero />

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
            <div
              role="group"
              aria-label={t.hero.scenarioLabel}
              className="flex flex-wrap gap-2 rounded-pill bg-white/10 p-2"
            >
              {(['normal', 'shortage', 'cut'] as const).map((sc) => {
                const active = scenario === sc
                return (
                  <button
                    key={sc}
                    type="button"
                    aria-pressed={active}
                    disabled={replanning || !basePlan}
                    onClick={() => pickScenario(sc)}
                    className={`min-h-[44px] rounded-pill px-5 text-sm font-semibold transition ${
                      active
                        ? 'bg-offwhite text-forest'
                        : 'bg-transparent text-offwhite hover:bg-white/10'
                    }`}
                  >
                    {t.hero.scenarios[sc]}
                  </button>
                )
              })}
            </div>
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
      <div className="mx-auto mt-6 max-w-[1240px] px-4 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-line bg-cardbg px-4 py-2.5 text-xs text-muted">
          <span>{t.honesty.sampleBanner}</span>
          {plan && (
            <span className="font-semibold text-ink">
              {t.honesty.weatherSource}: {plan.weather_source} ({plan.et0_today_mm} mm ET₀)
            </span>
          )}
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
            onClick={loadPlan}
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
                <NeedScoreBreakdown plot={selectedPlot} />
              </div>
            )}
          </section>
        </>
      )}

      <SabhaLoop />
    </div>
  )
}
