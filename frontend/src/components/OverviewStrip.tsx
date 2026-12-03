import { useEffect, useState } from 'react'
import { getBhoomiStats, type BhoomiStats, type PlanResponse } from '../api/client'
import { useI18n } from '../i18n'
import type { RouteKey } from './TopNav'

interface OverviewStripProps {
  plan: PlanResponse | null
  onNavigate: (r: RouteKey) => void
  userName?: string
}

export function OverviewStrip({ plan, onNavigate, userName = 'Coordinator' }: OverviewStripProps) {
  const { t } = useI18n()
  const [bhoomiStats, setBhoomiStats] = useState<BhoomiStats | null>(null)

  useEffect(() => {
    getBhoomiStats().then(setBhoomiStats).catch(() => {})
  }, [])

  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'

  const activeFarmers = plan?.plots.length ?? 0
  const totalAcres = plan
    ? plan.plots.reduce((acc, p) => acc + (p.area_acre || 0), 0).toFixed(2)
    : '—'
  const critCount = plan?.supply_summary.critical_total ?? 0
  const rainMm = plan?.rain_next_48h_mm ?? 0
  const et0 = plan?.et0_today_mm ?? 0
  const pendingDocs = bhoomiStats?.pending_review_count ?? 0
  const totalDocs = bhoomiStats?.total_processed ?? 0
  const verifiedDocs = bhoomiStats?.verified_count ?? 0
  const accPct = bhoomiStats
    ? `${(bhoomiStats.avg_extraction_accuracy * 100).toFixed(1)}%`
    : '0.0%'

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
      metric: `${totalAcres} acres · ${totalDocs} docs (${verifiedDocs} verified)`,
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
    <section className="mx-auto max-w-[1240px] space-y-6 px-4 pt-6 sm:px-8">
      {/* VasudhaMithra Command Centre Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#8A8578]">
            COMMAND CENTRE · {t.vm.brand.toUpperCase()}
          </span>
          <h2 className="mt-0.5 font-display text-2xl font-bold tracking-tight text-[#16241F] sm:text-4xl">
            {greeting}, {userName}.
          </h2>
          <p className="mt-1 text-xs text-[#737167] sm:text-sm">
            {t.vm.tagline} — Land digitization, GIS mapping, soil/crop telemetry, and NeerNeeti
            shared-borewell water allocation in one command centre.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => onNavigate('reports')}
            className="rounded-xl border border-[#DDD9CE] bg-[#FAF9F5] px-4 py-2 text-xs font-semibold text-[#16241F] hover:bg-[#F2EFE8]"
          >
            ↓ Export &amp; Reports
          </button>
          <button
            type="button"
            onClick={() => onNavigate('land')}
            className="rounded-xl bg-[#16241F] px-4 py-2 text-xs font-semibold text-white hover:bg-[#22382F]"
          >
            + Upload Land Document
          </button>
        </div>
      </div>

      {/* Attention / All-Clear Banner */}
      {pendingDocs > 0 ? (
        <div className="flex flex-col items-start justify-between gap-3 rounded-xl border border-[#E6E3DB] bg-[#FAF3EE] p-4 sm:flex-row sm:items-center">
          <div>
            <div className="text-sm font-bold text-[#16241F]">
              {pendingDocs} land record(s) pending human verification
            </div>
            <div className="text-xs text-[#737167]">
              Review extracted fields, verify with HMAC-SHA256, and send mapped parcels to NeerNeeti.
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('land')}
            className="text-xs font-bold text-[#B25432] hover:text-[#C25F39]"
          >
            Open Verification Desk →
          </button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C5E8D9] bg-[#EBF7F2] p-4">
          <div className="text-xs font-semibold text-[#1D8374]">
            ✓ Land digitization queue clear ({totalDocs} processed, {verifiedDocs} verified) ·{' '}
            {activeFarmers} active plots in NeerNeeti Water Plan
          </div>
          <button
            type="button"
            onClick={() => onNavigate('land')}
            className="text-xs font-bold text-[#1D8374] hover:underline"
          >
            Upload New Land Record →
          </button>
        </div>
      )}

      {/* VasudhaMithra 4-Card KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#E6E3DB] bg-[#FAF9F5] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[#8A8578]">
            Land Docs Processed
          </div>
          <div className="mt-1.5 font-display text-2xl font-bold text-[#16241F]">
            {totalDocs}{' '}
            <span className="text-xs font-normal text-[#737167]">({accPct} avg OCR)</span>
          </div>
        </div>
        <div className="rounded-xl border border-[#E6E3DB] bg-[#FAF9F5] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[#8A8578]">
            Verified &amp; Mapped Area
          </div>
          <div className="mt-1.5 font-display text-2xl font-bold text-[#1D8374]">
            {totalAcres} ac
          </div>
        </div>
        <div className="rounded-xl border border-[#E6E3DB] bg-[#FAF9F5] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[#8A8578]">
            Water Plan Coverage
          </div>
          <div className="mt-1.5 font-display text-2xl font-bold text-[#16241F]">
            {plan ? `${plan.supply_summary.covered_pct}%` : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-[#E6E3DB] bg-[#FAF9F5] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-[#8A8578]">
            Sabha Quorum Required
          </div>
          <div className="mt-1.5 font-display text-2xl font-bold text-[#D9714B]">
            {plan?.quorum ?? '—'} of {activeFarmers}
          </div>
        </div>
      </div>

      {/* 6 Integrated Agricultural Intelligence Modules */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {modules.map((m) => (
          <button
            key={m.key}
            type="button"
            onClick={() => onNavigate(m.key)}
            className="flex flex-col justify-between rounded-xl border border-[#E6E3DB] bg-[#FAF9F5] p-4 text-left transition hover:border-[#16241F] hover:bg-white"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="rounded-full bg-[#16241F]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#16241F]">
                  {m.code} · {m.kn}
                </span>
                <span className="text-[11px] font-medium text-[#737167]">Open →</span>
              </div>
              <h3 className="mt-2 font-display text-lg font-bold text-[#16241F]">{m.title}</h3>
              <p className="mt-1 text-xs text-[#737167]">{m.desc}</p>
            </div>
            <div className="mt-3 border-t border-[#E6E3DB] pt-2 text-xs font-semibold text-[#1D8374]">
              {m.metric}
            </div>
          </button>
        ))}
      </div>
    </section>
  )
}
