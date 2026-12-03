import type { PlanResponse } from '../api/client'
import { useI18n } from '../i18n'

interface RituClimateProps {
  plan: PlanResponse | null
}

export function RituClimate({ plan }: RituClimateProps) {
  const { t } = useI18n()
  const et0 = plan?.et0_today_mm ?? null
  const rain = plan?.rain_next_48h_mm ?? null
  const source = plan?.weather_source ?? 'offline_sample'
  const isSample = source !== 'open-meteo'

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <span className="inline-block rounded-pill bg-forest/10 px-3 py-1 text-xs font-semibold text-forest">
        {t.vm.modules.ritu.code} · {t.vm.modules.ritu.kn}
      </span>
      <h1 className="mt-2 font-display text-3xl font-bold text-ink sm:text-4xl">
        {t.vm.modules.ritu.title}
      </h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">{t.vm.modules.ritu.desc}</p>

      <div className="mt-4 rounded-2xl border border-line bg-cardbg px-4 py-3 text-xs font-semibold text-ink">
        Weather Source: <span className="text-forest">{source}</span>{' '}
        {isSample && '(Offline sample / cached values — live forecast unavailable offline)'}
      </div>

      <div className="mt-6 grid gap-5 sm:grid-cols-3">
        <div className="rounded-card border border-line bg-white p-6">
          <div className="text-xs font-semibold uppercase text-muted">Reference ET₀ Today</div>
          <div className="mt-2 font-display text-3xl font-bold text-ink">
            {et0 !== null ? `${et0} mm/day` : '—'}
          </div>
          <p className="mt-2 text-xs text-muted">
            Feeds directly into NeedScore crop evapotranspiration demand (ETc = Kc × ET₀).
          </p>
        </div>

        <div className="rounded-card border border-line bg-white p-6">
          <div className="text-xs font-semibold uppercase text-muted">48h Rain Forecast</div>
          <div className="mt-2 font-display text-3xl font-bold text-ink">
            {rain !== null ? `${rain} mm` : '—'}
          </div>
          <p className="mt-2 text-xs text-muted">
            Rain-aware dampening reduces irrigation urgency when significant rainfall is expected.
          </p>
        </div>

        <div className="rounded-card border border-line bg-white p-6">
          <div className="text-xs font-semibold uppercase text-muted">Heat / Drought Advisory</div>
          <div className="mt-2 font-display text-xl font-bold text-ink">
            {et0 !== null && et0 >= 5.5 && (rain ?? 0) < 2
              ? 'Elevated ET₀ Watch'
              : 'Normal Seasonal Window'}
          </div>
          <p className="mt-2 text-xs text-muted">
            Derived strictly from current ET₀ and 48h rainfall inputs; use Water Management scenarios
            to simulate shortages.
          </p>
        </div>
      </div>
    </div>
  )
}
