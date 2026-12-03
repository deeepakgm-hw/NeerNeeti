import { useEffect, useState } from 'react'
import turfArea from '@turf/area'
import {
  createPlot,
  getLedger,
  getMap,
  updateBorewell,
  type LedgerPot,
  type MapResponse,
  type PlanResponse,
} from '../api/client'
import { ScenarioToggle, type ScenarioKey } from '../components/ScenarioToggle'
import { LeafletMap, type MapMode } from '../components/map/LeafletMap'
import { PlotDetailPanel } from '../components/map/PlotDetailPanel'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres, formatMinutes } from '../utils/format'

interface LandMapProps {
  plan: PlanResponse | null
  scenario: ScenarioKey
  replanning: boolean
  replanError: string | null
  onPickScenario: (sc: ScenarioKey) => void
  onPlanDataChanged: () => Promise<void>
}

const DEFAULT_BOREWELL = { lat: 14.4644, lng: 75.9218, label: 'Shared Borewell' }

export function LandMap({
  plan,
  scenario,
  replanning,
  replanError,
  onPickScenario,
  onPlanDataChanged,
}: LandMapProps) {
  const { lang, t } = useI18n()
  const [mapData, setMapData] = useState<MapResponse | null>(null)
  const [pots, setPots] = useState<LedgerPot[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedPlotId, setSelectedPlotId] = useState<string | null>('A')
  const [timeMin, setTimeMin] = useState<number>(390)
  const [playing, setPlaying] = useState<boolean>(false)

  // Mode: view | set_borewell | draw_field
  const [mode, setMode] = useState<MapMode>('view')
  const [draftVertices, setDraftVertices] = useState<[number, number][]>([])
  const [showNewForm, setShowNewForm] = useState(false)
  const [drawnAcres, setDrawnAcres] = useState<number>(0)
  const [newFarmer, setNewFarmer] = useState('')
  const [newCrop, setNewCrop] = useState('tomato')
  const [newSoil, setNewSoil] = useState('red_loam')
  const [newStage, setNewStage] = useState('mid')
  const [newConveyance, setNewConveyance] = useState<'channel' | 'pipe'>('channel')
  const [submitting, setSubmitting] = useState(false)

  const loadMap = () => {
    setLoading(true)
    setError(null)
    Promise.all([getMap(), getLedger(14)])
      .then(([m, l]) => {
        setMapData(m)
        setPots(l.pots)
        if (m.plots.length > 0 && !selectedPlotId) {
          setSelectedPlotId(m.plots[0].id)
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : t.common.error))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadMap()
  }, [])

  // Play at 1 simulated hour per 3 seconds -> 5 min every 250 ms
  useEffect(() => {
    if (!playing) return
    const timer = window.setInterval(() => {
      setTimeMin((prev) => (prev >= 1200 ? 360 : prev + 5))
    }, 250)
    return () => window.clearInterval(timer)
  }, [playing])

  const windows = plan?.supply_summary.windows ?? []
  const inPowerWindow = windows.some(([ws, we]) => timeMin >= ws && timeMin < we)
  const receivingPlot =
    inPowerWindow && plan
      ? plan.plots.find((p) => p.slots.some(([s, e]) => timeMin >= s && timeMin < e)) ?? null
      : null

  const pumpRate =
    (plan?.supply_summary as { effective_pump_rate_lpm?: number } | undefined)
      ?.effective_pump_rate_lpm ??
    plan?.supply_summary.pump_rate_lpm ??
    300

  const deliveredSoFar = (slots: [number, number][], maxLitres: number) => {
    let mins = 0
    slots.forEach(([s, e]) => {
      if (timeMin > s) {
        mins += Math.min(e, timeMin) - s
      }
    })
    return Math.min(maxLitres, Math.round(mins * pumpRate))
  }

  const handlePickBorewell = async (lat: number, lng: number) => {
    if (!window.confirm(t.map.confirmBorewell)) return
    setError(null)
    try {
      const updated = await updateBorewell({ lat, lng })
      setMapData(updated)
      setMode('view')
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    }
  }

  const handleResetVillage = async () => {
    setError(null)
    try {
      const updated = await updateBorewell(DEFAULT_BOREWELL)
      setMapData(updated)
      setMode('view')
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    }
  }

  const handleFinishDraw = () => {
    if (draftVertices.length < 3) {
      setError('Polygon must have at least 3 vertices.')
      return
    }
    const closed = [...draftVertices, draftVertices[0]]
    const m2 = turfArea({ type: 'Polygon', coordinates: [closed] })
    setDrawnAcres(Number((m2 / 4046.86).toFixed(3)))
    setError(null)
    setShowNewForm(true)
  }

  const handleCreatePlot = async (e: React.FormEvent) => {
    e.preventDefault()
    if (draftVertices.length < 3) return
    setSubmitting(true)
    setError(null)
    try {
      const closed = [...draftVertices, draftVertices[0]]
      const created = await createPlot({
        farmer: newFarmer.trim() || 'Farmer',
        crop_key: newCrop,
        soil_key: newSoil,
        stage: newStage,
        geometry: { type: 'Polygon', coordinates: [closed] },
        conveyance_type: newConveyance,
      })
      setShowNewForm(false)
      setDraftVertices([])
      setMode('view')
      setNewFarmer('')
      await Promise.all([loadMap(), onPlanDataChanged()])
      setSelectedPlotId(created.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setSubmitting(false)
    }
  }

  const selectedMapPlot = mapData?.plots.find((p) => p.id === selectedPlotId) ?? null
  const selectedPlanPlot = plan?.plots.find((p) => p.id === selectedPlotId) ?? null
  const selectedPot = pots.find((p) => p.plot_id === selectedPlotId) ?? null

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-8 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-bold text-ink sm:text-4xl">{t.map.title}</h1>
          <p className="mt-2 max-w-2xl text-sm text-muted sm:text-base">{t.map.subtitle}</p>
        </div>

        <ScenarioToggle
          scenario={scenario}
          disabled={replanning || !plan}
          onPick={onPickScenario}
          variant="light"
        />
      </div>

      {/* Coordinator Map Tools Bar */}
      <div className="mt-5 flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          aria-pressed={mode === 'set_borewell'}
          onClick={() => {
            setShowNewForm(false)
            setDraftVertices([])
            setMode((m) => (m === 'set_borewell' ? 'view' : 'set_borewell'))
          }}
          className={`min-h-[44px] rounded-pill px-4 text-sm font-semibold transition ${
            mode === 'set_borewell'
              ? 'bg-turmeric text-ink'
              : 'border border-line bg-white text-ink hover:border-forest'
          }`}
        >
          {t.map.setBorewell}
        </button>

        <button
          type="button"
          onClick={handleResetVillage}
          className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-sm font-semibold text-muted transition hover:border-forest hover:text-ink"
        >
          {t.map.resetVillage}
        </button>

        <button
          type="button"
          aria-pressed={mode === 'draw_field'}
          onClick={() => {
            setShowNewForm(false)
            setDraftVertices([])
            setMode((m) => (m === 'draw_field' ? 'view' : 'draw_field'))
          }}
          className={`min-h-[44px] rounded-pill px-4 text-sm font-semibold transition ${
            mode === 'draw_field'
              ? 'bg-forest text-offwhite'
              : 'border border-line bg-white text-ink hover:border-forest'
          }`}
        >
          {t.map.drawField}
        </button>

        {mode === 'draw_field' && !showNewForm && (
          <>
            <button
              type="button"
              disabled={draftVertices.length === 0}
              onClick={() => setDraftVertices((v) => v.slice(0, -1))}
              className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-xs font-semibold text-ink disabled:opacity-40"
            >
              {t.map.undoPoint}
            </button>
            <button
              type="button"
              disabled={draftVertices.length < 3}
              onClick={handleFinishDraw}
              className="min-h-[44px] rounded-pill bg-tealwater px-4 text-xs font-semibold text-white disabled:opacity-40"
            >
              {t.map.finishDraw} ({draftVertices.length})
            </button>
            <button
              type="button"
              onClick={() => {
                setDraftVertices([])
                setMode('view')
              }}
              className="min-h-[44px] rounded-pill border border-line bg-white px-4 text-xs font-semibold text-clayred"
            >
              {t.map.cancel}
            </button>
          </>
        )}
      </div>

      {mode === 'set_borewell' && (
        <p className="mt-2 text-xs font-semibold text-forest">{t.map.setBorewellHint}</p>
      )}
      {mode === 'draw_field' && !showNewForm && (
        <p className="mt-2 text-xs font-semibold text-tealwater">{t.map.drawHint}</p>
      )}

      {/* Time Slider Bar */}
      <div className="mt-4 rounded-card border border-line bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-4">
          <button
            type="button"
            aria-pressed={playing}
            onClick={() => setPlaying((p) => !p)}
            className="min-h-[44px] min-w-[88px] rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite transition hover:opacity-95"
          >
            {playing ? t.map.pause : t.map.play}
          </button>

          <div className="min-w-[200px] flex-1">
            <div className="flex items-baseline justify-between text-xs">
              <label htmlFor="map-time-slider" className="font-semibold text-muted">
                {t.map.timeSliderLabel} ·{' '}
                <span className="font-display text-base font-bold text-ink">
                  {formatMinutes(timeMin)}
                </span>
              </label>
              <span className="text-muted">{t.map.speedNote}</span>
            </div>
            <input
              id="map-time-slider"
              type="range"
              min={360}
              max={1200}
              step={5}
              value={timeMin}
              onChange={(e) => {
                setPlaying(false)
                setTimeMin(Number(e.target.value))
              }}
              className="mt-1.5 w-full accent-forest"
            />
          </div>

          <div
            role="status"
            aria-live="polite"
            className={`rounded-pill px-4 py-1.5 text-xs font-semibold ${
              receivingPlot
                ? 'bg-tealwater text-white'
                : !inPowerWindow
                  ? 'border border-line bg-cardbg text-muted'
                  : 'bg-turmeric/20 text-ink'
            }`}
          >
            {receivingPlot
              ? `${t.map.receivingNow}: ${receivingPlot.id} · ${receivingPlot.farmer}`
              : !inPowerWindow
                ? t.map.pumpOff
                : t.map.idleWindow}
          </div>
        </div>
      </div>

      {loading && !mapData && (
        <div className="py-16 text-center text-muted">{t.common.loading}</div>
      )}

      {(error || replanError) && (
        <div className="mt-4 rounded-2xl border border-clayred/40 bg-clayred/10 p-4 text-sm font-semibold text-clayred">
          {error || replanError}
        </div>
      )}

      {/* New Drawn Plot Form */}
      {showNewForm && (
        <form
          onSubmit={handleCreatePlot}
          className="mt-4 rounded-card border border-forest/30 bg-white p-5 shadow-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-xl font-bold text-forest">{t.map.newPlotTitle}</h2>
            <span className="rounded-pill bg-cardbg px-3 py-1 text-xs font-semibold text-ink">
              {t.map.areaLabel}: {drawnAcres} {t.map.acresUnit}
            </span>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <input
              required
              value={newFarmer}
              onChange={(e) => setNewFarmer(e.target.value)}
              placeholder={t.map.farmerName}
              aria-label={t.map.farmerName}
              className="min-h-[44px] rounded-xl border border-line bg-cardbg px-3 text-sm"
            />
            <select
              value={newCrop}
              onChange={(e) => setNewCrop(e.target.value)}
              aria-label={t.map.cropLabel}
              className="min-h-[44px] rounded-xl border border-line bg-cardbg px-3 text-sm"
            >
              <option value="paddy">Paddy</option>
              <option value="tomato">Tomato</option>
              <option value="ragi">Ragi</option>
              <option value="groundnut">Groundnut</option>
              <option value="maize">Maize</option>
              <option value="areca">Areca nut</option>
            </select>
            <select
              value={newSoil}
              onChange={(e) => setNewSoil(e.target.value)}
              aria-label={t.map.soilLabel}
              className="min-h-[44px] rounded-xl border border-line bg-cardbg px-3 text-sm"
            >
              <option value="red_loam">Red loam</option>
              <option value="sandy_loam">Sandy loam</option>
              <option value="black_clay">Black clay</option>
            </select>
            <select
              value={newStage}
              onChange={(e) => setNewStage(e.target.value)}
              aria-label={t.map.stageLabel}
              className="min-h-[44px] rounded-xl border border-line bg-cardbg px-3 text-sm"
            >
              <option value="initial">Initial</option>
              <option value="development">Development</option>
              <option value="mid">Mid</option>
              <option value="late">Late</option>
            </select>
            <select
              value={newConveyance}
              onChange={(e) => setNewConveyance(e.target.value as 'channel' | 'pipe')}
              aria-label={t.map.conveyanceLabel}
              className="min-h-[44px] rounded-xl border border-line bg-cardbg px-3 text-sm"
            >
              <option value="channel">Channel</option>
              <option value="pipe">Pipe</option>
            </select>
          </div>
          <div className="mt-4 flex gap-2">
            <button
              type="submit"
              disabled={submitting}
              className="min-h-[44px] rounded-pill bg-forest px-6 text-sm font-semibold text-offwhite"
            >
              {submitting ? t.common.loading : t.map.saveField}
            </button>
            <button
              type="button"
              onClick={() => {
                setShowNewForm(false)
                setDraftVertices([])
                setMode('view')
              }}
              className="min-h-[44px] rounded-pill border border-line px-5 text-sm font-semibold text-muted"
            >
              {t.map.cancel}
            </button>
          </div>
        </form>
      )}

      {mapData && (
        <div className="mt-6 grid items-start gap-6 md:grid-cols-12">
          <div className="min-w-0 space-y-5 md:col-span-7 lg:col-span-8">
            <LeafletMap
              mapData={mapData}
              planPlots={plan?.plots ?? []}
              selectedPlotId={selectedPlotId}
              activeReceivingId={receivingPlot?.id ?? null}
              mode={mode}
              draftVertices={draftVertices}
              onSelectPlot={setSelectedPlotId}
              onPickBorewell={handlePickBorewell}
              onAddDrawVertex={(lng, lat) => setDraftVertices((v) => [...v, [lng, lat]])}
              onFinishDraw={handleFinishDraw}
            />

            {/* Visible Legend */}
            <div className="rounded-card border border-line bg-white p-4 text-xs">
              <div className="font-semibold text-ink">{t.map.legendTitle}</div>
              <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2 text-muted">
                {(['Critical', 'High', 'Medium', 'Low'] as const).map((tier) => (
                  <span key={tier} className="inline-flex items-center gap-1.5">
                    <span
                      className="inline-block h-3 w-3 rounded-sm"
                      style={{ backgroundColor: TIER_COLORS[tier].fill }}
                      aria-hidden="true"
                    />
                    {t.tiers[tier]}
                  </span>
                ))}
                <span>{t.map.legendChannel}</span>
                <span>{t.map.legendFar}</span>
              </div>
            </div>

            {/* Plan time panel */}
            {plan && (
              <div className="rounded-card border border-line bg-white p-5">
                <h2 className="font-display text-lg font-bold text-ink">
                  {t.map.planTimeTitle} ({formatMinutes(timeMin)})
                </h2>
                <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                  {plan.plots.map((p) => {
                    const soFar = deliveredSoFar(p.slots, p.litres)
                    const active = receivingPlot?.id === p.id
                    return (
                      <div
                        key={p.id}
                        className={`rounded-xl border p-3 text-xs ${
                          active ? 'border-tealwater bg-tealwater/10' : 'border-line bg-cardbg'
                        }`}
                      >
                        <div className="font-semibold text-ink">
                          {p.id} · {p.farmer}
                        </div>
                        <div className="mt-0.5 font-display text-sm font-bold text-ink">
                          {formatLitres(soFar)} / {formatLitres(p.litres)} L
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Screen-reader & quick-jump text list alternative */}
            <div className="rounded-card border border-line bg-white p-5">
              <h2 className="font-display text-lg font-bold text-ink">
                {t.map.nearBorewellTitle}
              </h2>
              <ul className="mt-3 divide-y divide-line/60 text-sm">
                {[...mapData.plots]
                  .sort((a, b) => (a.distance_m ?? 999999) - (b.distance_m ?? 999999))
                  .map((p) => (
                    <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <button
                        type="button"
                        onClick={() => setSelectedPlotId(p.id)}
                        className="min-h-[44px] text-left font-semibold text-ink hover:text-forest hover:underline"
                      >
                        {p.id} · {p.farmer} ({lang === 'en' ? p.crop_en : p.crop_kn}, {p.area_acre}{' '}
                        {t.map.acresUnit})
                      </button>
                      <div className="flex items-center gap-2 text-xs text-muted">
                        <span>{p.distance_m !== null ? `${p.distance_m} m` : '—'}</span>
                        {p.unmapped && (
                          <span className="rounded-pill border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-semibold text-amber-800">
                            {t.addFarmer.unmappedBadge}
                          </span>
                        )}
                        {p.far_from_borewell && (
                          <span className="rounded-pill border border-line bg-cardbg px-2.5 py-0.5 font-semibold">
                            {t.map.farChip}
                          </span>
                        )}
                      </div>
                    </li>
                  ))}
              </ul>
            </div>

            {/* Receipts list under the map */}
            {plan && plan.receipts.length > 0 && (
              <div className="rounded-card border border-line bg-cardbg p-5">
                <h3 className="font-display text-lg font-bold text-forest">
                  {t.turns.receiptsTitle} ({plan.receipts.length})
                </h3>
                <ul className="mt-3 space-y-2 text-sm text-ink">
                  {plan.receipts.map((r) => (
                    <li
                      key={r.plot}
                      className="rounded-xl border border-line bg-white px-4 py-2 font-medium"
                    >
                      {lang === 'en' ? r.text_en : r.text_kn}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div
            className={`${
              selectedMapPlot
                ? 'fixed inset-x-0 bottom-0 z-[1100] max-h-[75vh] overflow-y-auto p-3 md:static md:z-auto md:max-h-none md:p-0'
                : ''
            } min-w-0 md:col-span-5 lg:col-span-4`}
          >
            <PlotDetailPanel
              mapPlot={selectedMapPlot}
              planPlot={selectedPlanPlot}
              pot={selectedPot}
              weights={plan?.weights}
              onClose={() => setSelectedPlotId(null)}
            />
          </div>
        </div>
      )}
    </div>
  )
}
