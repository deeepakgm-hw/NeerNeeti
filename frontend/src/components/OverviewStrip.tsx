import type { PlanResponse } from '../api/client'
import { useI18n } from '../i18n'
import type { RouteKey } from './TopNav'

interface OverviewStripProps {
  plan: PlanResponse | null
  onNavigate: (r: RouteKey) => void
}

export function OverviewStrip({ plan, onNavigate }: OverviewStripProps) {
  const { t } = useI18n()
  const activeFarmers = plan?.plots.length ?? 0
  const totalAcres = plan
    ? plan.plots.reduce((acc, p) => acc + (p.area_acre || 0), 0).toFixed(2)
    : '—'
  const critCount = plan?.supply_summary.critical_total ?? 0
  const rainMm = plan?.rain_next_48h_mm ?? 0
  const et0 = plan?.et0_today_mm ?? 0

  const modules: {
    key: RouteKey
    code: string
    kn: string
    title: string
    desc: string
    metric: string
  }[] = [
    {
      key: 'land',
      code: t.vm.modules.bhoomi.code,
      kn: t.vm.modules.bhoomi.kn,
      title: t.vm.modules.bhoomi.title,
      desc: t.vm.modules.bhoomi.desc,
      metric: `${totalAcres} acres · Pending OCR: 0 (offline)`,
    },
    {
      key: 'soil',
      code: t.vm.modules.mrida.code,
      kn: t.vm.modules.mrida.kn,
      title: t.vm.modules.mrida.title,
      desc: t.vm.modules.mrida.desc,
      metric: `${activeFarmers} plots tracked`,
    },
    {
      key: 'crops',
      code: t.vm.modules.fasal.code,
      kn: t.vm.modules.fasal.kn,
      title: t.vm.modules.fasal.title,
      desc: t.vm.modules.fasal.desc,
      metric: `${activeFarmers} active · ${critCount} Critical`,
    },
    {
      key: 'water',
      code: t.vm.modules.neerneeti.code,
      kn: t.vm.modules.neerneeti.kn,
      title: t.vm.modules.neerneeti.title,
      desc: t.vm.modules.neerneeti.desc,
      metric: plan ? `${plan.supply_summary.covered_pct}% need covered` : '—',
    },
    {
      key: 'climate',
      code: t.vm.modules.ritu.code,
      kn: t.vm.modules.ritu.kn,
      title: t.vm.modules.ritu.title,
      desc: t.vm.modules.ritu.desc,
      metric: `ET₀ ${et0} mm · Rain ${rainMm} mm`,
    },
    {
      key: 'services',
      code: t.vm.modules.sahay.code,
      kn: t.vm.modules.sahay.kn,
      title: t.vm.modules.sahay.title,
      desc: t.vm.modules.sahay.desc,
      metric: `${activeFarmers} registered farmers`,
    },
  ]

  return (
    <section className="mx-auto max-w-[1240px] px-4 pt-10 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-forest">
            {t.vm.brand} · {t.vm.brandKn}
          </span>
          <h2 className="mt-1 font-display text-2xl font-bold text-ink sm:text-3xl">
            Agricultural Intelligence Modules
          </h2>
        </div>
        <div className="text-xs text-muted">
          Pending SIH doc verification: 0 · Weather: {plan?.weather_source ?? 'offline_sample'}
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {modules.map((m) => (
          <button
            key={m.key}
            type="button"
            onClick={() => onNavigate(m.key)}
            className="flex flex-col justify-between rounded-card border border-line bg-cardbg p-5 text-left transition hover:border-forest hover:bg-white"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="rounded-pill bg-forest/10 px-2.5 py-0.5 text-xs font-semibold text-forest">
                  {m.code} · {m.kn}
                </span>
                <span className="text-xs font-medium text-muted">Open →</span>
              </div>
              <h3 className="mt-2.5 font-display text-lg font-bold text-ink">{m.title}</h3>
              <p className="mt-1 text-xs text-muted">{m.desc}</p>
            </div>
            <div className="mt-3 border-t border-line/70 pt-2 text-xs font-semibold text-forest">
              {m.metric}
            </div>
          </button>
        ))}
      </div>
    </section>
  )
}
