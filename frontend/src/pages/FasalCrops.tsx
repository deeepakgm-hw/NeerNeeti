import type { PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres } from '../utils/format'

interface FasalCropsProps {
  plots: PlotPlan[]
}

export function FasalCrops({ plots }: FasalCropsProps) {
  const { lang, t } = useI18n()

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <span className="inline-block rounded-pill bg-forest/10 px-3 py-1 text-xs font-semibold text-forest">
        {t.vm.modules.fasal.code} · {t.vm.modules.fasal.kn}
      </span>
      <h1 className="mt-2 font-display text-3xl font-bold text-ink sm:text-4xl">
        {t.vm.modules.fasal.title}
      </h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">{t.vm.modules.fasal.desc}</p>

      <p className="mt-3 text-xs text-muted">
        Crop parameters and NeedScore urgency are illustrative decision-support values from the
        active village dataset, not certified agronomic advice.
      </p>

      <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {plots.map((p) => {
          const col = TIER_COLORS[p.tier]
          return (
            <div key={p.id} className="rounded-card border border-line bg-white p-5 shadow-sm">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold uppercase text-muted">
                    Plot {p.id} · {p.farmer}
                  </div>
                  <h2 className="mt-1 font-display text-xl font-bold text-ink">
                    {lang === 'en' ? p.crop_en : p.crop_kn}
                  </h2>
                </div>
                <span
                  className="rounded-pill px-3 py-1 text-xs font-semibold"
                  style={{ backgroundColor: col.fill, color: col.fg }}
                >
                  {p.tier} ({Math.round(p.need * 100)})
                </span>
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-xl bg-cardbg p-2.5">
                  <dt className="text-muted">Growth Stage</dt>
                  <dd className="mt-0.5 font-semibold capitalize text-ink">{p.stage}</dd>
                </div>
                <div className="rounded-xl bg-cardbg p-2.5">
                  <dt className="text-muted">Area</dt>
                  <dd className="mt-0.5 font-semibold text-ink">{p.area_acre} acres</dd>
                </div>
                <div className="rounded-xl bg-cardbg p-2.5">
                  <dt className="text-muted">Crop Demand</dt>
                  <dd className="mt-0.5 font-semibold text-ink">{formatLitres(p.demand_L)} L</dd>
                </div>
                <div className="rounded-xl bg-cardbg p-2.5">
                  <dt className="text-muted">Crop Type</dt>
                  <dd className="mt-0.5 font-semibold text-ink">
                    {p.is_perennial ? 'Perennial (Lifeline eligible)' : 'Seasonal'}
                  </dd>
                </div>
              </dl>

              <p className="mt-3 text-xs text-muted">
                {lang === 'en' ? p.reason_en : p.reason_kn}
              </p>
            </div>
          )
        })}
      </div>
    </div>
  )
}
