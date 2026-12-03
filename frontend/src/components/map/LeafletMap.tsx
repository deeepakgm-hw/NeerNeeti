import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { MapResponse, PlotPlan } from '../../api/client'
import { useI18n } from '../../i18n'
import { TIER_COLORS } from '../../utils/format'

interface LeafletMapProps {
  mapData: MapResponse
  planPlots: PlotPlan[]
  selectedPlotId: string | null
  onSelectPlot: (id: string) => void
}

const TIER_DASH: Record<PlotPlan['tier'], string | undefined> = {
  Critical: undefined,
  High: '8 4',
  Medium: '4 4',
  Low: '2 6',
}

const BOREWELL_SVG = `
<div style="display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;background:#123D2B;border:3px solid #FFFFFF;box-shadow:0 2px 8px rgba(0,0,0,0.35);">
  <svg viewBox="0 0 24 24" width="20" height="20" fill="#38BDF8" aria-hidden="true">
    <path d="M12 2.5C12 2.5 5.5 10.1 5.5 14.5C5.5 18.09 8.41 21 12 21C15.59 21 18.5 18.09 18.5 14.5C18.5 10.1 12 2.5 12 2.5Z"/>
  </svg>
</div>`

export function LeafletMap({
  mapData,
  planPlots,
  selectedPlotId,
  onSelectPlot,
}: LeafletMapProps) {
  const { t } = useI18n()
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const tileLayerRef = useRef<L.TileLayer | null>(null)
  const overlayGroupRef = useRef<L.LayerGroup | null>(null)
  const fittedRef = useRef(false)

  const [isOffline, setIsOffline] = useState<boolean>(() => !navigator.onLine)
  const [tileRetryKey, setTileRetryKey] = useState(0)

  // Initialize Leaflet map once with proper StrictMode cleanup
  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const map = L.map(el, {
      center: [mapData.borewell.lat, mapData.borewell.lng],
      zoom: 16,
      zoomControl: true,
    })
    L.control.scale({ imperial: false, metric: true }).addTo(map)
    const overlays = L.layerGroup().addTo(map)

    mapRef.current = map
    overlayGroupRef.current = overlays
    fittedRef.current = false

    return () => {
      map.remove()
      mapRef.current = null
      tileLayerRef.current = null
      overlayGroupRef.current = null
    }
  }, [])

  // Manage online/offline events & tile layer
  useEffect(() => {
    const map = mapRef.current
    const el = containerRef.current
    if (!map || !el) return

    const switchToOffline = () => {
      if (tileLayerRef.current) {
        map.removeLayer(tileLayerRef.current)
        tileLayerRef.current = null
      }
      el.classList.add('leaflet-offline-grid')
      setIsOffline(true)
    }

    if (!navigator.onLine || isOffline) {
      switchToOffline()
    } else {
      el.classList.remove('leaflet-offline-grid')
      let errCount = 0
      const layer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      })
      layer.on('tileerror', () => {
        errCount += 1
        if (errCount >= 3) {
          switchToOffline()
        }
      })
      layer.addTo(map)
      tileLayerRef.current = layer
    }

    const handleOffline = () => switchToOffline()
    window.addEventListener('offline', handleOffline)
    return () => {
      window.removeEventListener('offline', handleOffline)
      if (tileLayerRef.current && mapRef.current) {
        mapRef.current.removeLayer(tileLayerRef.current)
        tileLayerRef.current = null
      }
    }
  }, [isOffline, tileRetryKey])

  // Render borewell, channel lines, and plot polygons
  useEffect(() => {
    const map = mapRef.current
    const group = overlayGroupRef.current
    if (!map || !group) return

    group.clearLayers()
    const planById = new Map(planPlots.map((p) => [p.id, p]))

    // Channel lines from borewell to plot centroids
    mapData.plots.forEach((p) => {
      L.polyline(
        [
          [mapData.borewell.lat, mapData.borewell.lng],
          [p.centroid.lat, p.centroid.lng],
        ],
        {
          color: '#0B6E79',
          weight: 2.5,
          opacity: 0.65,
          dashArray: '6 6',
        },
      ).addTo(group)
    })

    // Plot polygons
    mapData.plots.forEach((p) => {
      if (!p.geometry) return
      const ringLatLng: [number, number][] = p.geometry.coordinates[0].map(([lng, lat]) => [
        lat,
        lng,
      ])
      const planPlot = planById.get(p.id)
      const tier = planPlot?.tier ?? 'Medium'
      const col = TIER_COLORS[tier]
      const isSelected = p.id === selectedPlotId

      const poly = L.polygon(ringLatLng, {
        color: isSelected ? '#0F1A14' : col.fill,
        weight: isSelected ? 4 : 2.5,
        dashArray: isSelected ? undefined : TIER_DASH[tier],
        fillColor: col.fill,
        fillOpacity: 0.45,
      })

      poly.bindTooltip(`${p.id} · ${p.farmer} (${t.tiers[tier]})`, {
        permanent: true,
        direction: 'center',
        className: 'plot-label-tooltip',
      })
      poly.on('click', () => onSelectPlot(p.id))
      poly.addTo(group)
    })

    // Borewell marker (inline SVG divIcon)
    const borewellIcon = L.divIcon({
      html: BOREWELL_SVG,
      className: '',
      iconSize: [36, 36],
      iconAnchor: [18, 18],
    })
    L.marker([mapData.borewell.lat, mapData.borewell.lng], { icon: borewellIcon })
      .bindTooltip(mapData.borewell.label, { direction: 'top', offset: [0, -16] })
      .addTo(group)

    if (!fittedRef.current && mapData.bounds) {
      map.fitBounds(mapData.bounds, { padding: [36, 36] })
      fittedRef.current = true
    }
  }, [mapData, planPlots, selectedPlotId, t, onSelectPlot])

  const retryTiles = () => {
    setIsOffline(false)
    setTileRetryKey((k) => k + 1)
  }

  return (
    <div className="relative h-[460px] w-full overflow-hidden rounded-card border border-line bg-offwhite md:h-[580px]">
      <div ref={containerRef} className="h-full w-full" />

      {isOffline && (
        <div className="absolute right-3 top-3 z-[1000] flex items-center gap-2 rounded-pill border border-forest/30 bg-white/95 px-3.5 py-1.5 text-xs font-semibold text-forest shadow-sm">
          <span>{t.map.offlineBadge}</span>
          <button
            type="button"
            onClick={retryTiles}
            className="rounded-pill bg-forest px-2.5 py-1 text-[11px] font-semibold text-offwhite hover:opacity-90"
          >
            {t.map.tryTilesAgain}
          </button>
        </div>
      )}
    </div>
  )
}
