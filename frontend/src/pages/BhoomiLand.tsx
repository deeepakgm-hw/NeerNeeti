import { useEffect, useState } from 'react'
import {
  checkBhoomiToken,
  getBhoomiAuditTrail,
  getBhoomiStats,
  getMap,
  listBhoomiRecords,
  lookupBhoomiGis,
  onboardBhoomiToWater,
  uploadBhoomiDocument,
  verifyBhoomiRecord,
  type BhoomiAuditItem,
  type BhoomiLandRecord,
  type BhoomiStats,
  type MapResponse,
} from '../api/client'
import type { RouteKey } from '../components/TopNav'
import { useI18n } from '../i18n'

interface BhoomiLandProps {
  onNavigate: (r: RouteKey) => void
  onPlanDataChanged?: () => Promise<void>
}

export function BhoomiLand({ onNavigate, onPlanDataChanged }: BhoomiLandProps) {
  const { lang, t } = useI18n()
  const [mapData, setMapData] = useState<MapResponse | null>(null)
  const [records, setRecords] = useState<BhoomiLandRecord[]>([])
  const [stats, setStats] = useState<BhoomiStats | null>(null)
  const [auditLogs, setAuditLogs] = useState<BhoomiAuditItem[]>([])
  const [pendingCount, setPendingCount] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [docLang, setDocLang] = useState('en')
  const [statusMsg, setStatusMsg] = useState<string | null>(null)
  const [surveyQuery, setSurveyQuery] = useState('145/2')
  const [gisResult, setGisResult] = useState<string | null>(null)
  const [tokenCheckMsg, setTokenCheckMsg] = useState<string | null>(null)
  const [onboardingId, setOnboardingId] = useState<string | null>(null)

  const refresh = () => {
    getMap().then(setMapData).catch(() => {})
    listBhoomiRecords()
      .then((res) => {
        setRecords(res.records)
        setPendingCount(res.pending_count)
      })
      .catch(() => {})
    getBhoomiStats().then(setStats).catch(() => {})
    getBhoomiAuditTrail(10).then(setAuditLogs).catch(() => {})
  }

  useEffect(() => {
    refresh()
  }, [])

  const mappedCount = mapData ? mapData.plots.filter((p) => !p.unmapped).length : 0
  const unmappedCount = mapData ? mapData.plots.filter((p) => p.unmapped).length : 0
  const totalAcres = mapData
    ? mapData.plots.reduce((acc, p) => acc + (p.area_acre || 0), 0).toFixed(2)
    : '—'

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setStatusMsg(null)
    try {
      const res = await uploadBhoomiDocument(file, docLang)
      setStatusMsg(
        res.ocr.ok
          ? `Extracted ${res.id} via ${res.ocr.provider} (${Math.round(res.ocr.confidence * 100)}% confidence)`
          : `Saved ${res.id} (${res.ocr.error || 'OCR unavailable'})`,
      )
      refresh()
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleVerify = async (rec: BhoomiLandRecord, decision: 'VERIFIED' | 'REJECTED') => {
    const res = await verifyBhoomiRecord(rec.id, decision, rec.fields)
    setStatusMsg(
      `${rec.id} marked ${res.status}${res.verification_token ? ` · Token: ${res.verification_token}` : ''}`,
    )
    refresh()
  }

  const handleCheckToken = async (rec: BhoomiLandRecord) => {
    if (!rec.verification_token) return
    const res = await checkBhoomiToken(rec.id, rec.verification_token)
    setTokenCheckMsg(
      `${rec.id}: Token ${res.token_valid ? 'VALID' : 'INVALID'} · Audit Chain ${
        res.audit_chain_valid ? 'VALID' : 'BROKEN'
      }`,
    )
  }

  const handleGisLookup = async (e: React.FormEvent) => {
    e.preventDefault()
    setGisResult(null)
    try {
      const p = await lookupBhoomiGis(surveyQuery)
      setGisResult(`${p.parcel_id}: ${p.area_gis} acres (${p.source})`)
    } catch (err) {
      setGisResult(err instanceof Error ? err.message : 'Not found')
    }
  }

  const handleOnboardToWater = async (rec: BhoomiLandRecord) => {
    setOnboardingId(rec.id)
    setStatusMsg(null)
    try {
      const res = await onboardBhoomiToWater(rec.id, {
        crop_key: 'ragi',
        soil_key: 'red_loam',
        stage: 'development',
        conveyance_type: 'channel',
      })
      setStatusMsg(`Onboarded Plot ${res.plot_id} (${res.farmer}) into NeerNeeti Water Allocation!`)
      await onPlanDataChanged?.()
      refresh()
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Onboarding failed')
    } finally {
      setOnboardingId(null)
    }
  }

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

      {/* Honest Parcel & Document Metrics */}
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
            Pending Document Review
          </div>
          <div className="mt-2 font-display text-3xl font-bold text-ink">{pendingCount}</div>
        </div>
      </div>

      {/* Live Document Digitization & Verification */}
      <div className="mt-8 rounded-card border border-line bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-xl font-bold text-ink">
              Land Record Digitization &amp; Verification (Bhoomi OCR)
            </h2>
            <p className="mt-1 text-xs text-muted">
              Upload Pahani / RTC / 7-12 images or text extracts. Runs offline Tesseract OCR,
              multilingual field extraction, GIS cross-check, and human verification with SHA-256
              audit chaining.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={docLang}
              onChange={(e) => setDocLang(e.target.value)}
              className="min-h-[40px] rounded-pill border border-line bg-cardbg px-3 text-xs font-semibold text-ink"
            >
              <option value="en">English</option>
              <option value="kn">Kannada</option>
              <option value="hi">Hindi</option>
              <option value="mr">Marathi</option>
              <option value="ta">Tamil</option>
              <option value="te">Telugu</option>
            </select>
            <label className="inline-flex min-h-[40px] cursor-pointer items-center rounded-pill bg-forest px-4 text-xs font-semibold text-offwhite hover:opacity-95">
              {uploading ? 'Processing...' : 'Upload Document'}
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.txt"
                onChange={handleUpload}
                className="hidden"
              />
            </label>
          </div>
        </div>

        {statusMsg && (
          <div className="mt-4 rounded-xl border border-tealwater/40 bg-tealwater/10 px-4 py-2 text-xs font-semibold text-ink">
            {statusMsg}
          </div>
        )}
        {tokenCheckMsg && (
          <div className="mt-2 rounded-xl border border-forest/40 bg-forest/10 px-4 py-2 text-xs font-semibold text-forest">
            {tokenCheckMsg}
          </div>
        )}

        {records.length === 0 ? (
          <p className="mt-4 text-sm text-muted">
            No land documents uploaded yet. Upload a PNG/JPEG scan or `.txt` land record extract to
            begin human-in-the-loop verification.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {records.map((rec) => (
              <div key={rec.id} className="rounded-2xl border border-line bg-cardbg p-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold text-ink">
                    {rec.id} · {rec.filename}{' '}
                    <span className="text-xs font-normal text-muted">({rec.ocr_provider})</span>
                  </div>
                  <span className="rounded-pill bg-white px-3 py-0.5 text-xs font-semibold text-forest">
                    {rec.status}
                  </span>
                </div>
                <div className="mt-2 grid gap-2 text-xs sm:grid-cols-3">
                  <div>Survey: {rec.fields.survey_number || '—'}</div>
                  <div>Khata: {rec.fields.khata_number || '—'}</div>
                  <div>Owner: {rec.fields.owner_name || '—'}</div>
                  <div>Area: {rec.fields.plot_area || '—'}</div>
                  <div>Village: {rec.fields.village || '—'}</div>
                  <div>District: {rec.fields.district || '—'}</div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {rec.status !== 'VERIFIED' && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleVerify(rec, 'VERIFIED')}
                        className="rounded-pill bg-tealwater px-3.5 py-1.5 text-xs font-semibold text-white"
                      >
                        ✓ Verify &amp; Sign
                      </button>
                      <button
                        type="button"
                        onClick={() => handleVerify(rec, 'REJECTED')}
                        className="rounded-pill border border-clayred/40 bg-white px-3.5 py-1.5 text-xs font-semibold text-clayred"
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {rec.verification_token && (
                    <button
                      type="button"
                      onClick={() => handleCheckToken(rec)}
                      className="rounded-pill border border-forest/40 bg-white px-3.5 py-1.5 text-xs font-semibold text-forest"
                    >
                      Verify QR Token ({rec.verification_token})
                    </button>
                  )}
                  {rec.status === 'VERIFIED' && !rec.plot_id && (
                    <button
                      type="button"
                      disabled={onboardingId === rec.id}
                      onClick={() => handleOnboardToWater(rec)}
                      className="rounded-pill bg-[#D9714B] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#C25F39] disabled:opacity-60"
                    >
                      {onboardingId === rec.id ? 'Onboarding...' : 'Send to NeerNeeti Water Plan →'}
                    </button>
                  )}
                  {rec.plot_id && (
                    <button
                      type="button"
                      onClick={() => onNavigate('water')}
                      className="rounded-pill bg-forest px-3.5 py-1.5 text-xs font-semibold text-offwhite"
                    >
                      View Plot {rec.plot_id} in Water Management →
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Cadastral GIS Lookup */}
      <div className="mt-8 rounded-card border border-line bg-white p-6">
        <h2 className="font-display text-xl font-bold text-ink">Cadastral Survey GIS Lookup</h2>
        <form onSubmit={handleGisLookup} className="mt-3 flex flex-wrap items-center gap-2">
          <input
            value={surveyQuery}
            onChange={(e) => setSurveyQuery(e.target.value)}
            placeholder="e.g. 145/2"
            className="min-h-[40px] rounded-xl border border-line px-3 text-sm text-ink"
          />
          <button
            type="submit"
            className="min-h-[40px] rounded-pill bg-forest px-4 text-xs font-semibold text-offwhite"
          >
            Lookup Parcel
          </button>
          {gisResult && <span className="text-xs font-semibold text-forest">{gisResult}</span>}
        </form>
      </div>

      {/* Parcel Registry */}
      <div className="mt-8 rounded-card border border-line bg-white p-6">
        <h2 className="font-display text-xl font-bold text-ink">Registered Village Plots</h2>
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

      {/* Command Centre Analytics & SHA-256 Audit Trail */}
      <div className="mt-8 grid gap-6 md:grid-cols-12">
        <div className="rounded-card border border-line bg-white p-6 md:col-span-5">
          <h2 className="font-display text-xl font-bold text-ink">Command Centre Analytics</h2>
          <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-cardbg p-3">
              <dt className="text-muted">Total Processed</dt>
              <dd className="mt-1 font-display text-2xl font-bold text-ink">
                {stats?.total_processed ?? 0}
              </dd>
            </div>
            <div className="rounded-xl bg-cardbg p-3">
              <dt className="text-muted">Verified Records</dt>
              <dd className="mt-1 font-display text-2xl font-bold text-tealwater">
                {stats?.verified_count ?? 0}
              </dd>
            </div>
            <div className="rounded-xl bg-cardbg p-3">
              <dt className="text-muted">Avg OCR Confidence</dt>
              <dd className="mt-1 font-display text-2xl font-bold text-ink">
                {stats ? `${Math.round(stats.avg_extraction_accuracy * 100)}%` : '0%'}
              </dd>
            </div>
            <div className="rounded-xl bg-cardbg p-3">
              <dt className="text-muted">Pending Review</dt>
              <dd className="mt-1 font-display text-2xl font-bold text-[#D9714B]">
                {stats?.pending_review_count ?? 0}
              </dd>
            </div>
          </dl>
        </div>

        <div className="rounded-card border border-line bg-white p-6 md:col-span-7">
          <h2 className="font-display text-xl font-bold text-ink">SHA-256 Land Audit Trail</h2>
          {auditLogs.length === 0 ? (
            <p className="mt-3 text-xs text-muted">
              No audit events recorded yet. Upload or verify a land record to start the hash chain.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-line/60 text-xs">
              {auditLogs.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <div>
                    <span className="font-semibold text-ink">{a.record_id}</span> ·{' '}
                    <span className="text-forest">{a.action}</span>
                  </div>
                  <span className="font-mono text-[11px] text-muted">
                    {a.entry_hash.slice(0, 14)}…
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
