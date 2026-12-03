import { useState } from 'react'
import { createPlot } from '../api/client'
import { useI18n } from '../i18n'

interface AddFarmerModalProps {
  open: boolean
  onClose: () => void
  onCreated: () => Promise<void>
}

export function AddFarmerModal({ open, onClose, onCreated }: AddFarmerModalProps) {
  const { t } = useI18n()
  const [farmer, setFarmer] = useState('')
  const [phone, setPhone] = useState('')
  const [cropKey, setCropKey] = useState('ragi')
  const [stage, setStage] = useState('development')
  const [soilKey, setSoilKey] = useState('red_loam')
  const [areaAcre, setAreaAcre] = useState('1.0')
  const [conveyance, setConveyance] = useState<'channel' | 'pipe'>('channel')
  const [distanceM, setDistanceM] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!open) return null

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!farmer.trim()) return
    setSaving(true)
    setError(null)
    try {
      await createPlot({
        farmer: farmer.trim(),
        crop_key: cropKey,
        soil_key: soilKey,
        stage,
        area_acre: Math.max(0.1, Number(areaAcre) || 1.0),
        conveyance_type: conveyance,
        geometry: null,
        distance_m: distanceM.trim() ? Math.max(0, Number(distanceM) || 0) : undefined,
        phone: phone.trim(),
        notes: notes.trim(),
      })
      setFarmer('')
      setPhone('')
      setDistanceM('')
      setNotes('')
      await onCreated()
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-farmer-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-lg rounded-card border border-line bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="add-farmer-title" className="font-display text-2xl font-bold text-ink">
              {t.addFarmer.title}
            </h2>
            <p className="mt-1 text-sm text-muted">{t.addFarmer.subtitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-pill border border-line px-3 py-1 text-xs font-semibold text-muted hover:text-ink"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 grid gap-3 sm:grid-cols-2">
          <label className="sm:col-span-1">
            <span className="text-xs font-semibold text-ink">{t.addFarmer.nameLabel} *</span>
            <input
              required
              value={farmer}
              onChange={(e) => setFarmer(e.target.value)}
              placeholder="e.g. Ramesh"
              className="mt-1 w-full rounded-xl border border-line px-3 py-2 text-sm text-ink"
            />
          </label>

          <label className="sm:col-span-1">
            <span className="text-xs font-semibold text-ink">{t.addFarmer.phoneLabel}</span>
            <input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="Optional"
              className="mt-1 w-full rounded-xl border border-line px-3 py-2 text-sm text-ink"
            />
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.cropLabel}</span>
            <select
              value={cropKey}
              onChange={(e) => setCropKey(e.target.value)}
              className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink"
            >
              <option value="paddy">Paddy</option>
              <option value="ragi">Ragi</option>
              <option value="maize">Maize</option>
              <option value="groundnut">Groundnut</option>
              <option value="tomato">Tomato</option>
              <option value="areca">Areca</option>
            </select>
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.stageLabel}</span>
            <select
              value={stage}
              onChange={(e) => setStage(e.target.value)}
              className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink"
            >
              <option value="initial">Initial</option>
              <option value="development">Development</option>
              <option value="mid">Mid-season</option>
              <option value="late">Late</option>
            </select>
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.soilLabel}</span>
            <select
              value={soilKey}
              onChange={(e) => setSoilKey(e.target.value)}
              className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink"
            >
              <option value="red_loam">Red Loam</option>
              <option value="sandy_loam">Sandy Loam</option>
              <option value="black_clay">Black Clay</option>
            </select>
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.areaLabel}</span>
            <input
              type="number"
              step="0.1"
              min="0.1"
              max="20"
              value={areaAcre}
              onChange={(e) => setAreaAcre(e.target.value)}
              className="mt-1 w-full rounded-xl border border-line px-3 py-2 text-sm text-ink"
            />
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.conveyanceLabel}</span>
            <select
              value={conveyance}
              onChange={(e) => setConveyance(e.target.value as 'channel' | 'pipe')}
              className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink"
            >
              <option value="channel">Open channel</option>
              <option value="pipe">Pipe</option>
            </select>
          </label>

          <label>
            <span className="text-xs font-semibold text-ink">{t.addFarmer.distanceLabel}</span>
            <input
              type="number"
              min="0"
              value={distanceM}
              onChange={(e) => setDistanceM(e.target.value)}
              placeholder="Village median if empty"
              className="mt-1 w-full rounded-xl border border-line px-3 py-2 text-sm text-ink"
            />
          </label>

          <label className="sm:col-span-2">
            <span className="text-xs font-semibold text-ink">{t.addFarmer.notesLabel}</span>
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional notes"
              className="mt-1 w-full rounded-xl border border-line px-3 py-2 text-sm text-ink"
            />
          </label>

          {error && (
            <div className="sm:col-span-2 rounded-xl border border-clayred/40 bg-clayred/10 px-3 py-2 text-xs font-semibold text-clayred">
              {error}
            </div>
          )}

          <div className="sm:col-span-2 mt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[44px] rounded-pill border border-line px-5 text-sm font-semibold text-ink"
            >
              {t.addFarmer.cancelBtn}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="min-h-[44px] rounded-pill bg-forest px-6 text-sm font-semibold text-offwhite transition hover:opacity-95 disabled:opacity-60"
            >
              {saving ? t.common.loading : t.addFarmer.submitBtn}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
