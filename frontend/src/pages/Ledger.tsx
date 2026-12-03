import { useEffect, useState } from 'react'
import {
  getBenchmark,
  getLedger,
  runBenchmarkApi,
  tamperDemoPassbook,
  updateSettings,
  verifyPassbook,
  type BenchmarkResults,
  type LedgerResponse,
  type PassbookVerifyResponse,
} from '../api/client'
import { useI18n } from '../i18n'
import { formatLitres } from '../utils/format'

interface LedgerProps {
  onPlanDataChanged: () => Promise<void>
}

const CAP_OPTIONS = [0, 0.04, 0.08, 0.15]

export function Ledger({ onPlanDataChanged }: LedgerProps) {
  const { t } = useI18n()
  const [days, setDays] = useState<7 | 14>(14)
  const [data, setData] = useState<LedgerResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [savingCap, setSavingCap] = useState(false)
  const [benchmark, setBenchmark] = useState<BenchmarkResults | null>(null)
  const [runningBench, setRunningBench] = useState(false)
  const [passbook, setPassbook] = useState<PassbookVerifyResponse | null>(null)
  const [verifyingPassbook, setVerifyingPassbook] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = (d: 7 | 14) => {
    setLoading(true)
    setError(null)
    getLedger(d)
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : t.common.error))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load(days)
  }, [days])

  useEffect(() => {
    getBenchmark()
      .then((res) => setBenchmark(res.results))
      .catch(() => {})
    verifyPassbook()
      .then(setPassbook)
      .catch(() => {})
  }, [])

  const handleVerifyPassbook = async () => {
    setVerifyingPassbook(true)
    try {
      setPassbook(await verifyPassbook())
    } finally {
      setVerifyingPassbook(false)
    }
  }

  const handleTamperDemo = async () => {
    setVerifyingPassbook(true)
    try {
      await tamperDemoPassbook()
      setPassbook(await verifyPassbook())
      load(days)
    } finally {
      setVerifyingPassbook(false)
    }
  }

  const handleRunBenchmark = async () => {
    setRunningBench(true)
    try {
      const res = await runBenchmarkApi()
      setBenchmark(res.results)
    } finally {
      setRunningBench(false)
    }
  }

  const changeCap = async (cap: number) => {
    setSavingCap(true)
    try {
      await updateSettings({ nudge_cap: cap })
      await load(days)
      await onPlanDataChanged()
    } finally {
      setSavingCap(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl font-bold text-ink">{t.ledger.title}</h1>
          <p className="mt-2 max-w-2xl text-sm text-muted sm:text-base">{t.ledger.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-pill border border-line bg-white p-1">
            {([7, 14] as const).map((d) => (
              <button
                key={d}
                type="button"
                aria-pressed={days === d}
                onClick={() => setDays(d)}
                className={`min-h-[44px] rounded-pill px-4 text-sm font-semibold transition ${
                  days === d ? 'bg-forest text-offwhite' : 'text-muted hover:text-ink'
                }`}
              >
                {d === 7 ? t.ledger.days7 : t.ledger.days14}
              </button>
            ))}
          </div>
        </div>
      </div>

      {loading && !data && (
        <div className="py-16 text-center text-muted">{t.common.loading}</div>
      )}

      {error && (
        <div className="mt-6 rounded-2xl border border-clayred/40 bg-clayred/10 p-4 text-sm font-semibold text-clayred">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* Controls & Gap */}
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            <div className="rounded-card border border-line bg-white p-6">
              <div className="text-sm font-semibold text-muted">{t.ledger.nudgeCap}</div>
              <div className="mt-3 flex flex-wrap gap-2">
                {CAP_OPTIONS.map((cap) => {
                  const active = Math.abs(data.nudge_cap - cap) < 1e-4
                  return (
                    <button
                      key={cap}
                      type="button"
                      disabled={savingCap}
                      aria-pressed={active}
                      onClick={() => changeCap(cap)}
                      className={`min-h-[44px] rounded-pill px-4 text-sm font-semibold transition ${
                        active
                          ? 'bg-forest text-offwhite'
                          : 'border border-line bg-cardbg text-ink hover:border-forest'
                      }`}
                    >
                      {cap.toFixed(2)}
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="flex items-center justify-between rounded-card border border-line bg-white p-6">
              <div>
                <div className="text-sm font-semibold text-muted">{t.ledger.fairnessGap}</div>
                <div className="mt-1 font-display text-4xl font-bold text-ink">
                  {Math.round(data.fairness_gap * 100)} pts
                </div>
              </div>
              <div className="text-right text-xs text-muted">
                {data.days}d window
              </div>
            </div>
          </div>

          {/* Dynamic Pots Grid */}
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data.pots.map((pot) => {
              const pct = Math.min(100, Math.round(pot.received_ratio * 100))
              const isLow = pot.received_ratio < 0.65
              const fillCol = isLow ? '#E8B33A' : '#0B6E79'
              return (
                <div
                  key={pot.plot_id}
                  className="flex flex-col items-center rounded-card border border-line bg-white p-5 text-center"
                >
                  <div className="font-display text-lg font-bold text-ink">
                    {pot.plot_id} · {pot.farmer}
                  </div>
                  {/* Pot SVG Gauge */}
                  <svg viewBox="0 0 100 110" className="my-3 h-28 w-24" aria-hidden="true">
                    <defs>
                      <clipPath id={`pot-${pot.plot_id}`}>
                        <path d="M22,22 L78,22 L84,48 C86,80 74,98 50,98 C26,98 14,80 16,48 Z" />
                      </clipPath>
                    </defs>
                    <path
                      d="M22,22 L78,22 L84,48 C86,80 74,98 50,98 C26,98 14,80 16,48 Z"
                      fill="#E9EEE6"
                      stroke="#DDE3DA"
                      strokeWidth="2"
                    />
                    <rect
                      x="10"
                      y={98 - (76 * pct) / 100}
                      width="80"
                      height={(76 * pct) / 100 + 5}
                      fill={fillCol}
                      clipPath={`url(#pot-${pot.plot_id})`}
                    />
                    <rect x="18" y="14" width="64" height="10" rx="4" fill="#123D2B" />
                  </svg>
                  <div className="font-display text-2xl font-bold text-ink">{pct}%</div>
                  <div className="text-xs text-muted">{t.ledger.received}</div>
                  {pot.nudge > 0.001 && (
                    <span className="mt-2 rounded-pill bg-turmeric/25 px-3 py-0.5 text-xs font-semibold text-ink">
                      {t.ledger.nudge} +{pot.nudge.toFixed(2)}
                    </span>
                  )}
                </div>
              )
            })}
          </div>

          {/* 14-day ratio strip */}
          <div className="mt-8 rounded-card border border-line bg-white p-6">
            <h2 className="font-display text-xl font-bold text-ink">{t.ledger.stripTitle}</h2>
            <div className="mt-4 overflow-x-auto">
              <div className="inline-flex min-w-full flex-col gap-2">
                {data.pots.map((pot) => (
                  <div key={pot.plot_id} className="flex items-center gap-2">
                    <span className="w-24 shrink-0 text-xs font-semibold text-ink">
                      {pot.plot_id} {pot.farmer}
                    </span>
                    <div className="flex flex-1 gap-1">
                      {data.daily_strip.map((day) => {
                        const r = day.ratios[pot.plot_id] ?? 1
                        const bg =
                          r >= 0.85
                            ? 'bg-tealwater'
                            : r >= 0.65
                              ? 'bg-turmeric'
                              : 'bg-clayred'
                        return (
                          <div
                            key={day.date}
                            title={`${day.date}: ${Math.round(r * 100)}%`}
                            className={`h-6 flex-1 min-w-[16px] rounded ${bg}`}
                          />
                        )
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Benchmark panel */}
          <div className="mt-8 rounded-card border border-line bg-cardbg p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-xl font-bold text-ink">
                    {t.ledger.benchmarkTitle}
                  </h2>
                  <span className="rounded-pill bg-turmeric/25 px-3 py-0.5 text-xs font-semibold text-ink">
                    {t.ledger.simLabel}
                  </span>
                </div>
                {!benchmark && (
                  <p className="mt-1 text-sm text-muted">{t.ledger.benchmarkEmpty}</p>
                )}
              </div>
              <button
                type="button"
                disabled={runningBench}
                onClick={handleRunBenchmark}
                className="min-h-[44px] rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite transition hover:opacity-95 disabled:opacity-60"
              >
                {runningBench ? t.ledger.runningBenchmark : t.ledger.runBenchmark}
              </button>
            </div>

            {benchmark && (
              <>
                <div className="mt-4 rounded-2xl border border-line bg-white p-4 text-xs text-muted">
                  <p className="font-semibold text-ink">{t.ledger.tradeoffSummary}</p>
                  <p className="mt-1.5">{t.ledger.deficitNote}</p>
                </div>

                <div className="mt-5 grid gap-4 lg:grid-cols-3">
                  {(['normal', 'shortage', 'power_cut'] as const).map((sc) => {
                    const row = benchmark.scenarios[sc]
                    return (
                      <div key={sc} className="overflow-x-auto rounded-2xl border border-line bg-white p-4">
                        <h3 className="font-display text-lg font-bold text-forest">
                          {t.ledger.scenarios[sc]}
                        </h3>
                        <table className="mt-3 w-full text-xs">
                          <thead>
                            <tr className="border-b border-line text-muted">
                              <th className="py-1 text-left">Metric</th>
                              <th className="py-1 text-right font-bold text-forest">
                                {t.ledger.neerPolicy}
                              </th>
                              <th className="py-1 text-right">{t.ledger.areaPolicy}</th>
                              <th className="py-1 text-right">{t.ledger.fixedPolicy}</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-line/50">
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.critical_deficit_litre_days}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {formatLitres(row.neerneeti.critical_deficit_litre_days)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.area_proportional.critical_deficit_litre_days)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.fixed_rotation.critical_deficit_litre_days)}
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.critical_need_met_pct}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {row.neerneeti.critical_need_met_pct.toFixed(1)}%
                              </td>
                              <td className="py-1.5 text-right">
                                {row.area_proportional.critical_need_met_pct.toFixed(1)}%
                              </td>
                              <td className="py-1.5 text-right">
                                {row.fixed_rotation.critical_need_met_pct.toFixed(1)}%
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.total_need_met_pct}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {row.neerneeti.total_need_met_pct.toFixed(1)}%
                              </td>
                              <td className="py-1.5 text-right">
                                {row.area_proportional.total_need_met_pct.toFixed(1)}%
                              </td>
                              <td className="py-1.5 text-right">
                                {row.fixed_rotation.total_need_met_pct.toFixed(1)}%
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.fairness_gap}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {row.neerneeti.fairness_gap.toFixed(3)}
                              </td>
                              <td className="py-1.5 text-right">
                                {row.area_proportional.fairness_gap.toFixed(3)}
                              </td>
                              <td className="py-1.5 text-right">
                                {row.fixed_rotation.fairness_gap.toFixed(3)}
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.stress_plot_days}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {row.neerneeti.stress_plot_days}
                              </td>
                              <td className="py-1.5 text-right">
                                {row.area_proportional.stress_plot_days}
                              </td>
                              <td className="py-1.5 text-right">
                                {row.fixed_rotation.stress_plot_days}
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.water_beyond_need_L}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {formatLitres(row.neerneeti.water_beyond_need_L)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.area_proportional.water_beyond_need_L)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.fixed_rotation.water_beyond_need_L)}
                              </td>
                            </tr>
                            <tr>
                              <td className="py-1.5">{t.ledger.metrics.supply_unused_L}</td>
                              <td className="py-1.5 text-right font-bold text-forest">
                                {formatLitres(row.neerneeti.supply_unused_L)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.area_proportional.supply_unused_L)}
                              </td>
                              <td className="py-1.5 text-right">
                                {formatLitres(row.fixed_rotation.supply_unused_L)}
                              </td>
                            </tr>
                          </tbody>
                        </table>
                      </div>
                    )
                  })}
                </div>
              </>
            )}
          </div>

          {/* Tamper-evident Passbook */}
          <div className="mt-8 rounded-card border border-line bg-white p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-xl font-bold text-ink">
                    {t.ledger.passbookTitle}
                  </h2>
                  {passbook && (
                    <span
                      className={`rounded-pill px-3 py-0.5 text-xs font-semibold ${
                        passbook.valid
                          ? 'bg-tealwater text-white'
                          : 'bg-clayred text-white'
                      }`}
                    >
                      {passbook.valid
                        ? `${t.ledger.passbookValid} (${passbook.total_count})`
                        : `${t.ledger.passbookBroken} #${passbook.broken_id}`}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-muted">{t.ledger.passbookNote}</p>
                {passbook && (
                  <p className="mt-1 font-mono text-[11px] text-muted">
                    SHA-256: {passbook.latest_hash.slice(0, 16)}…
                  </p>
                )}
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={verifyingPassbook}
                  onClick={handleVerifyPassbook}
                  className="min-h-[44px] rounded-pill bg-forest px-4 text-xs font-semibold text-offwhite transition hover:opacity-95"
                >
                  {t.ledger.verifyChain}
                </button>
                <button
                  type="button"
                  disabled={verifyingPassbook}
                  onClick={handleTamperDemo}
                  className="min-h-[44px] rounded-pill border border-clayred/50 bg-clayred/10 px-4 text-xs font-semibold text-clayred transition hover:bg-clayred hover:text-white"
                >
                  {t.ledger.tamperDemo}
                </button>
              </div>
            </div>
          </div>

          {/* Delivery Log */}
          <div className="mt-8 rounded-card border border-line bg-white p-6">
            <h2 className="font-display text-xl font-bold text-ink">{t.ledger.logTitle}</h2>
            <div className="mt-4 max-h-80 overflow-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-line text-xs uppercase text-muted">
                  <tr>
                    <th className="py-2 pr-4">{t.ledger.date}</th>
                    <th className="py-2 pr-4">{t.ledger.plot}</th>
                    <th className="py-2 pr-4 text-right">{t.ledger.requested}</th>
                    <th className="py-2 pr-4 text-right">{t.ledger.allocated}</th>
                    <th className="py-2 pr-4 text-right">{t.ledger.delivered}</th>
                    <th className="py-2">{t.ledger.note}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {data.deliveries.slice(0, 30).map((d, idx) => (
                    <tr key={idx}>
                      <td className="py-2 pr-4 text-muted">{d.date}</td>
                      <td className="py-2 pr-4 font-semibold">{d.plot_id}</td>
                      <td className="py-2 pr-4 text-right">{formatLitres(d.requested_L)} L</td>
                      <td className="py-2 pr-4 text-right">{formatLitres(d.allocated_L)} L</td>
                      <td className="py-2 pr-4 text-right font-semibold">
                        {formatLitres(d.delivered_L)} L
                      </td>
                      <td className="py-2 text-xs text-muted">{d.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
