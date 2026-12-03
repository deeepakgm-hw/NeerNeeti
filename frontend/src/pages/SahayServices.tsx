import { useEffect, useState } from 'react'
import {
  fetchFarmers,
  updateFarmerStatus,
  type AuthUser,
  type FarmerItem,
} from '../api/client'
import type { RouteKey } from '../components/TopNav'
import { useI18n } from '../i18n'

interface SahayServicesProps {
  authUser: AuthUser | null
  onNavigate: (r: RouteKey) => void
  onOpenAddFarmer: () => void
  onFarmersChanged: () => Promise<void>
}

export function SahayServices({
  authUser,
  onNavigate,
  onOpenAddFarmer,
  onFarmersChanged,
}: SahayServicesProps) {
  const { t } = useI18n()
  const [farmers, setFarmers] = useState<FarmerItem[]>([])
  const [busyId, setBusyId] = useState<string | null>(null)

  const load = () => {
    fetchFarmers(true)
      .then((list) => setFarmers(list.filter((f) => f.role === 'farmer')))
      .catch(() => {})
  }

  useEffect(() => {
    load()
  }, [])

  const isCoord = !authUser || authUser.role === 'coordinator'

  const toggleStatus = async (f: FarmerItem) => {
    setBusyId(f.id)
    try {
      await updateFarmerStatus(f.id, f.status === 'active' ? 'inactive' : 'active')
      load()
      await onFarmersChanged()
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="inline-block rounded-pill bg-forest/10 px-3 py-1 text-xs font-semibold text-forest">
            {t.vm.modules.sahay.code} · {t.vm.modules.sahay.kn}
          </span>
          <h1 className="mt-2 font-display text-3xl font-bold text-ink sm:text-4xl">
            {t.vm.modules.sahay.title}
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted">{t.vm.modules.sahay.desc}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          {isCoord && (
            <button
              type="button"
              onClick={onOpenAddFarmer}
              className="min-h-[44px] rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite"
            >
              {t.addFarmer.btn}
            </button>
          )}
          <button
            type="button"
            onClick={() => onNavigate('reports')}
            className="min-h-[44px] rounded-pill border border-line bg-white px-5 text-sm font-semibold text-ink"
          >
            Reports &amp; Passbook
          </button>
          <button
            type="button"
            onClick={() => onNavigate('share')}
            className="min-h-[44px] rounded-pill border border-line bg-white px-5 text-sm font-semibold text-ink"
          >
            WhatsApp Share Card
          </button>
        </div>
      </div>

      {/* Unified Farmer Directory */}
      <div className="mt-8 rounded-card border border-line bg-white p-6">
        <h2 className="font-display text-xl font-bold text-ink">
          Registered Village Farmers ({farmers.filter((f) => f.status === 'active').length} active)
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-xs uppercase text-muted">
              <tr>
                <th className="py-2 pr-4">Farmer ID</th>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Plot</th>
                <th className="py-2 pr-4">Crop / Area</th>
                <th className="py-2 pr-4">Status</th>
                {isCoord && <th className="py-2">Action</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-line/60">
              {farmers.map((f) => (
                <tr key={f.id}>
                  <td className="py-2.5 pr-4 font-mono text-xs">{f.id}</td>
                  <td className="py-2.5 pr-4 font-semibold">{f.name}</td>
                  <td className="py-2.5 pr-4">{f.plot_id ?? '—'}</td>
                  <td className="py-2.5 pr-4">
                    {f.crop_key ?? '—'} · {f.area_acre ?? '—'} ac
                  </td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`rounded-pill px-2.5 py-0.5 text-xs font-semibold ${
                        f.status === 'active'
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-stone-200 text-stone-700'
                      }`}
                    >
                      {f.status}
                    </span>
                  </td>
                  {isCoord && (
                    <td className="py-2.5">
                      <button
                        type="button"
                        disabled={busyId === f.id}
                        onClick={() => toggleStatus(f)}
                        className="rounded-pill border border-line px-3 py-1 text-xs font-semibold text-ink hover:bg-cardbg disabled:opacity-50"
                      >
                        {f.status === 'active' ? 'Deactivate' : 'Reactivate'}
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Honest Scheme & Notifications Placeholder */}
      <div className="mt-8 grid gap-5 md:grid-cols-2">
        <div className="rounded-card border border-line bg-cardbg p-6">
          <h3 className="font-display text-lg font-bold text-ink">
            Government Scheme Information
          </h3>
          <p className="mt-2 text-xs text-muted">
            Placeholder directory for PM-KISAN, PMFBY, and state micro-irrigation subsidies.
            Eligibility and application status are NOT fabricated offline; verify directly on
            official state/central portals once online.
          </p>
        </div>
        <div className="rounded-card border border-line bg-cardbg p-6">
          <h3 className="font-display text-lg font-bold text-ink">Group Notifications</h3>
          <p className="mt-2 text-xs text-muted">
            Live Sabha vote updates, replanning alerts, and farmer additions broadcast automatically
            across connected local devices via WebSockets.
          </p>
        </div>
      </div>
    </div>
  )
}
