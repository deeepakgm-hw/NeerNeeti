import { useEffect, useState } from 'react'
import {
  getLedger,
  getMap,
  type LedgerPot,
  type MapResponse,
  type PlanResponse,
} from '../api/client'
import { LeafletMap } from '../components/map/LeafletMap'
import { PlotDetailPanel } from '../components/map/PlotDetailPanel'
import { useI18n } from '../i18n'

interface LandMapProps {
  plan: PlanResponse | null
}

export function LandMap({ plan }: LandMapProps) {
  const { t } = useI18n()
  const [mapData, setMapData] = useState<MapResponse | null>(null)
  const [pots, setPots] = useState<LedgerPot[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedPlotId, setSelectedPlotId] = useState<string | null>('A')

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

  const selectedMapPlot = mapData?.plots.find((p) => p.id === selectedPlotId) ?? null
  const selectedPlanPlot = plan?.plots.find((p) => p.id === selectedPlotId) ?? null
  const selectedPot = pots.find((p) => p.plot_id === selectedPlotId) ?? null

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-8 sm:px-8">
      <div>
        <h1 className="font-display text-3xl font-bold text-ink sm:text-4xl">{t.map.title}</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted sm:text-base">{t.map.subtitle}</p>
      </div>

      {loading && !mapData && (
        <div className="py-16 text-center text-muted">{t.common.loading}</div>
      )}

      {error && (
        <div className="mt-6 rounded-2xl border border-clayred/40 bg-clayred/10 p-4 text-sm font-semibold text-clayred">
          {error}
        </div>
      )}

      {mapData && (
        <div className="mt-6 grid items-start gap-6 md:grid-cols-12">
          <div className="min-w-0 md:col-span-7 lg:col-span-8">
            <LeafletMap
              mapData={mapData}
              planPlots={plan?.plots ?? []}
              selectedPlotId={selectedPlotId}
              onSelectPlot={setSelectedPlotId}
            />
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
