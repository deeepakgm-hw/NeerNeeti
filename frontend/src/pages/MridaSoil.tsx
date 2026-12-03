import type { PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { FieldUpdate } from './FieldUpdate'

interface MridaSoilProps {
  plots: PlotPlan[]
  onPlanDataChanged: () => Promise<void>
  onGoWater: () => void
}

export function MridaSoil({ plots, onPlanDataChanged, onGoWater }: MridaSoilProps) {
  const { lang, t } = useI18n()

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <span className="inline-block rounded-pill bg-forest/10 px-3 py-1 text-xs font-semibold text-forest">
        {t.vm.modules.mrida.code} · {t.vm.modules.mrida.kn}
      </span>
      <h1 className="mt-2 font-display text-3xl font-bold text-ink sm:text-4xl">
        {t.vm.modules.mrida.title}
      </h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">{t.vm.modules.mrida.desc}</p>

      <div className="mt-4 rounded-2xl border border-amber-300/70 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
        Experimental Notice: Image-based soil moisture estimation (Soil Photo Assist) is calibrated
        per plot and remains experimental until validated against gravimetric measurements. Unvalidated
        photo predictions never automatically change water allocation.
      </div>

      {/* Real Soil Status Table */}
      <div className="mt-6 rounded-card border border-line bg-white p-6">
        <h2 className="font-display text-xl font-bold text-ink">Current Plot Soil Observations</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-xs uppercase text-muted">
              <tr>
                <th className="py-2 pr-4">Plot</th>
                <th className="py-2 pr-4">Farmer</th>
                <th className="py-2 pr-4">Soil Type</th>
                <th className="py-2 pr-4">Depletion (Dr)</th>
                <th className="py-2 pr-4">RAW / TAW (mm)</th>
                <th className="py-2">Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/60">
              {plots.map((p) => (
                <tr key={p.id}>
                  <td className="py-2.5 pr-4 font-semibold">{p.id}</td>
                  <td className="py-2.5 pr-4">{p.farmer}</td>
                  <td className="py-2.5 pr-4">{p.soil_key}</td>
                  <td className="py-2.5 pr-4">{p.dr_mm} mm</td>
                  <td className="py-2.5 pr-4">
                    {p.raw_mm} / {p.taw_mm}
                  </td>
                  <td className="py-2.5">
                    <span className="rounded-pill bg-cardbg px-2.5 py-0.5 text-xs font-semibold">
                      {p.confidence}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-muted">
          {lang === 'en'
            ? 'Lab NPK / pH soil test records: not yet uploaded (honest empty state).'
            : 'ಪ್ರಯೋಗಾಲಯ NPK / pH ಮಣ್ಣು ಪರೀಕ್ಷೆ ದಾಖಲೆಗಳು: ಇನ್ನೂ ಅಪ್‌ಲೋಡ್ ಆಗಿಲ್ಲ.'}
        </p>
      </div>

      {/* Existing FieldUpdate + SoilPhotoAssist */}
      <div className="mt-6">
        <FieldUpdate
          plots={plots}
          onPlanDataChanged={onPlanDataChanged}
          onGoDashboard={onGoWater}
        />
      </div>
    </div>
  )
}
