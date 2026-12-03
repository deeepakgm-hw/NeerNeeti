import { useEffect, useState } from 'react'
import { getMap, type MapResponse } from '../api/client'
import type { RouteKey } from '../components/TopNav'
import { useI18n } from '../i18n'

interface BhoomiLandProps {
  onNavigate: (r: RouteKey) => void
}

export function BhoomiLand({ onNavigate }: BhoomiLandProps) {
  const { lang, t } = useI18n()
  const [mapData, setMapData] = useState<MapResponse | null>(null)
  const [selectedDocName, setSelectedDocName] = useState<string | null>(null)

  useEffect(() => {
    getMap().then(setMapData).catch(() => {})
  }, [])

  const mappedCount = mapData ? mapData.plots.filter((p) => !p.unmapped).length : 0
  const unmappedCount = mapData ? mapData.plots.filter((p) => p.unmapped).length : 0
  const totalAcres = mapData
    ? mapData.plots.reduce((acc, p) => acc + (p.area_acre || 0), 0).toFixed(2)
    : '—'

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="inline-block rounded-pill bg-forest/10 px-3 py-1 text-xs font-semibold text-forest">
            {t.vm.modules.bhoomi.code} · {t.vm.modules.bhoomi.kn}
          </span>
          <h1 className="mt-2 font-display text-3xl font-bold text-ink sm:text-4xl">
            {t.vm.modules.bhoomi.title}
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted">{t.vm.modules.bhoomi.desc}</p>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('map')}
          className="min-h-[44px] rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite transition hover:opacity-95"
        >
          Open Jala-Naksha GIS Map →
        </button>
      </div>

      {/* Honest Parcel Metrics */}
      <div className="mt-8 grid gap-4 sm:grid-cols-3">
        <div className="rounded-card border border-line bg-white p-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-muted">
            Total Mapped Area
          </div>
          <div className="mt-2 font-display text-3xl font-bold text-ink">{totalAcres} ac</div>
        </div>
        <div className="rounded-card border border-line bg-white p-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-muted">
            GIS Polygons / Unmapped
          </div>
          <div className="mt-2 font-display text-3xl font-bold text-ink">
            {mappedCount} / {unmappedCount}
          </div>
        </div>
        <div className="rounded-card border border-line bg-white p-5">
          <div className="text-xs font-semibold uppercase tracking-wide text-muted">
            SIH Document Verification
          </div>
          <div className="mt-2 text-sm font-semibold text-amber-800">
            Integration Boundary Ready (SIH Service Not Connected)
          </div>
        </div>
      </div>

      {/* Parcel Registry */}
      <div className="mt-8 rounded-card border border-line bg-white p-6">
        <h2 className="font-display text-xl font-bold text-ink">Registered Land Parcels</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-xs uppercase text-muted">
              <tr>
                <th className="py-2 pr-4">Parcel ID</th>
                <th className="py-2 pr-4">Farmer</th>
                <th className="py-2 pr-4">Crop</th>
                <th className="py-2 pr-4">Area (ac)</th>
                <th className="py-2 pr-4">GIS Status</th>
                <th className="py-2">Distance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/60">
              {(mapData?.plots ?? []).map((p) => (
                <tr key={p.id}>
                  <td className="py-2.5 pr-4 font-semibold">{p.id}</td>
                  <td className="py-2.5 pr-4">{p.farmer}</td>
                  <td className="py-2.5 pr-4">{lang === 'en' ? p.crop_en : p.crop_kn}</td>
                  <td className="py-2.5 pr-4">{p.area_acre}</td>
                  <td className="py-2.5 pr-4">
                    {p.unmapped ? (
                      <span className="rounded-pill bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                        Location not mapped
                      </span>
                    ) : (
                      <span className="rounded-pill bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                        {p.geometry_source} polygon
                      </span>
                    )}
                  </td>
                  <td className="py-2.5">{p.distance_m !== null ? `${p.distance_m} m` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* SIH Land-Record Digitizer Integration Boundary */}
      <div className="mt-8 rounded-card border border-amber-300/70 bg-amber-50/70 p-6">
        <h2 className="font-display text-xl font-bold text-ink">
          SIH Land-Record Digitizer & Verification Bridge
        </h2>
        <p className="mt-1 text-sm text-muted">
          Designed to connect to the existing SIH multi-service pipeline (OCR Pipeline, Extraction
          Engine, GIS Service, and SHA-256 Digital RoR / QR Certificate Generator). No verification
          result is fabricated when the external SIH services are offline.
        </p>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-line bg-white p-4">
            <div className="text-xs font-semibold uppercase text-muted">
              1. Document Upload Staging (Pahani / RTC / 7-12)
            </div>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => setSelectedDocName(e.target.files?.[0]?.name ?? null)}
              className="mt-3 block w-full text-xs text-ink"
            />
            {selectedDocName ? (
              <p className="mt-2 text-xs font-semibold text-amber-800">
                Staged locally: {selectedDocName} — connect SIH OCR service (`POST /ocr/extract`) to
                extract multilingual fields and route to human verification.
              </p>
            ) : (
              <p className="mt-2 text-xs text-muted">
                Pending verification queue: 0 (SIH API gateway not connected).
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-line bg-white p-4 text-xs text-ink">
            <div className="font-semibold uppercase text-muted">
              2. Documented SIH API Contract
            </div>
            <ul className="mt-2 space-y-1 font-mono text-[11px] text-ink/85">
              <li>POST /ocr/extract (7 Indic languages + deskew)</li>
              <li>POST /extraction/parse &amp; /extraction/validate</li>
              <li>GET /gis/parcel/{'{survey_number}'} (PostGIS area check)</li>
              <li>GET /verify/{'{certificate_id}'} (QR + SHA-256 audit)</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
