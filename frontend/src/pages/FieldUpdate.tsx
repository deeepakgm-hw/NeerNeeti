import { useState } from 'react'
import soilImg from '../assets/8d5e63d8f8b63327513bf04fa552a03e.svg'
import { postSoilUpdate, type PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { SoilPhotoAssist } from '../components/SoilPhotoAssist'

interface FieldUpdateProps {
  plots: PlotPlan[]
  onPlanDataChanged: () => Promise<void>
  onGoDashboard: () => void
}

type Choice = 'crumbles' | 'loose_ball' | 'sticky'

const CHOICE_COLORS: Record<Choice, string> = {
  crumbles: 'border-clayred bg-clayred/10',
  loose_ball: 'border-turmeric bg-turmeric/15',
  sticky: 'border-tealwater bg-tealwater/10',
}

export function FieldUpdate({ plots, onPlanDataChanged, onGoDashboard }: FieldUpdateProps) {
  const { lang, t } = useI18n()
  const [plotId, setPlotId] = useState<string>(plots[0]?.id ?? 'E')
  const [choice, setChoice] = useState<Choice>('crumbles')
  const [probePct, setProbePct] = useState<string>('')
  const [saving, setSaving] = useState(false)
  const [savedInfo, setSavedInfo] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleSave = async () => {
    setSaving(true)
    setError(null)
    setSavedInfo(null)
    try {
      const parsedProbe = probePct.trim() !== '' ? Number(probePct) : undefined
      const res = await postSoilUpdate({
        plot_id: plotId,
        choice: parsedProbe === undefined ? choice : undefined,
        probe_moisture_pct: parsedProbe,
      })
      await onPlanDataChanged()
      setSavedInfo(`${t.field.savedMsg} (${res.plot_id}: Dr ${res.dr_mm} mm · ${res.confidence})`)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-[430px] px-4 py-8">
      <div className="overflow-hidden rounded-card border border-line bg-white shadow-sm">
        <img src={soilImg} alt="" className="h-40 w-full object-cover" />
        <div className="p-6">
          <h1 className="font-display text-3xl font-bold text-ink">{t.field.title}</h1>
          <p className="mt-2 text-sm text-muted">{t.field.subtitle}</p>

          <label className="mt-5 block text-xs font-semibold uppercase tracking-wide text-muted">
            {t.field.selectPlot}
          </label>
          <select
            value={plotId}
            onChange={(e) => setPlotId(e.target.value)}
            className="mt-1.5 min-h-[48px] w-full rounded-2xl border border-line bg-cardbg px-4 text-sm font-semibold text-ink"
          >
            {plots.map((p) => (
              <option key={p.id} value={p.id}>
                {p.id} · {p.farmer} ({lang === 'en' ? p.crop_en : p.crop_kn})
              </option>
            ))}
          </select>

          <div className="mt-5 flex flex-col gap-3">
            {(['crumbles', 'loose_ball', 'sticky'] as const).map((c) => {
              const selected = choice === c && probePct.trim() === ''
              return (
                <button
                  key={c}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => {
                    setChoice(c)
                    setProbePct('')
                  }}
                  className={`min-h-[64px] rounded-2xl border-2 p-4 text-left transition ${
                    selected ? CHOICE_COLORS[c] : 'border-line bg-cardbg hover:border-muted/40'
                  }`}
                >
                  <div className="font-display text-lg font-bold text-ink">
                    {t.field.choices[c].title}
                  </div>
                  <div className="mt-0.5 text-xs text-muted">{t.field.choices[c].sub}</div>
                </button>
              )
            })}
          </div>

          <label className="mt-5 block text-xs font-semibold uppercase tracking-wide text-muted">
            {t.field.probeLabel}
          </label>
          <input
            type="number"
            min="0"
            max="100"
            step="0.5"
            value={probePct}
            onChange={(e) => setProbePct(e.target.value)}
            placeholder={t.field.probePlaceholder}
            className="mt-1.5 min-h-[48px] w-full rounded-2xl border border-line bg-cardbg px-4 text-sm text-ink"
          />

          <button
            type="button"
            disabled={saving}
            onClick={handleSave}
            className="mt-6 min-h-[48px] w-full rounded-pill bg-forest px-6 text-base font-semibold text-offwhite transition hover:opacity-95 disabled:opacity-60"
          >
            {saving ? t.common.loading : t.field.save}
          </button>

          {error && <p className="mt-3 text-sm font-semibold text-clayred">{error}</p>}
          {savedInfo && (
            <div className="mt-4 rounded-2xl bg-tealwater/10 p-3 text-sm font-semibold text-tealwater">
              <p>{savedInfo}</p>
              <button
                type="button"
                onClick={onGoDashboard}
                className="mt-2 underline"
              >
                {t.field.backToDash}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
