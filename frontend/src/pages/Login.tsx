import { useEffect, useState } from 'react'
import {
  demoSwitchRole,
  fetchFarmers,
  loginWithPin,
  logoutSession,
  type AuthUser,
  type FarmerItem,
} from '../api/client'
import farmlandHero from '../assets/farmland-hero.jpg'
import nnLogo from '../assets/nn-logo.png'
import { useI18n } from '../i18n'

interface LoginProps {
  authUser: AuthUser | null
  onAuthenticated: (user: AuthUser | null) => void
  onContinue: (target: 'dashboard' | 'farmer') => void
}

export function Login({ authUser, onAuthenticated, onContinue }: LoginProps) {
  const { t } = useI18n()
  const [roleTab, setRoleTab] = useState<'coordinator' | 'farmer'>('coordinator')
  const [farmers, setFarmers] = useState<FarmerItem[]>([])
  const [selectedFarmerId, setSelectedFarmerId] = useState('F-A')
  const [pin, setPin] = useState('0000')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchFarmers(false)
      .then((list) => {
        const onlyFarmers = list.filter((f) => f.role === 'farmer')
        setFarmers(onlyFarmers)
        if (onlyFarmers.length > 0 && !onlyFarmers.some((f) => f.id === selectedFarmerId)) {
          setSelectedFarmerId(onlyFarmers[0].id)
        }
      })
      .catch(() => {})
  }, [])

  const handlePinLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const fid = roleTab === 'coordinator' ? 'COORD-1' : selectedFarmerId
      const res = await loginWithPin(fid, pin)
      onAuthenticated(res.user)
      onContinue(res.user.role === 'farmer' ? 'farmer' : 'dashboard')
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setLoading(false)
    }
  }

  const handleDemoSwitch = async (fid: string, target: 'dashboard' | 'farmer') => {
    setLoading(true)
    setError(null)
    try {
      const res = await demoSwitchRole(fid)
      onAuthenticated(res.user)
      onContinue(target)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setLoading(false)
    }
  }

  const handleLogout = async () => {
    await logoutSession()
    onAuthenticated(null)
  }

  return (
    <div className="relative min-h-[calc(100vh-76px)] overflow-hidden bg-forest">
      <img
        src={farmlandHero}
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-cover object-center opacity-55"
      />
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-gradient-to-br from-forest/90 via-forest/75 to-black/70"
      />

      <div className="relative z-10 mx-auto flex max-w-[1040px] flex-col items-center justify-center px-4 py-12 sm:px-8">
        <div className="w-full max-w-md rounded-card border border-white/20 bg-white/95 p-6 shadow-2xl backdrop-blur sm:p-8">
          <div className="flex items-center gap-3">
            <img src={nnLogo} alt="NN" className="h-12 w-12 rounded-xl object-cover shadow" />
            <div>
              <h1 className="font-display text-2xl font-bold text-ink">{t.auth.loginTitle}</h1>
              <p className="text-xs text-muted">{t.auth.loginSubtitle}</p>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-amber-300/60 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            {t.auth.demoNotice}
          </div>

          {authUser && (
            <div className="mt-4 flex items-center justify-between rounded-xl border border-line bg-cardbg px-3 py-2 text-xs">
              <span>
                Signed in as <strong>{authUser.name}</strong> ({authUser.role})
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="font-semibold text-clayred hover:underline"
              >
                {t.auth.logout}
              </button>
            </div>
          )}

          <div className="mt-5 grid grid-cols-2 gap-2 rounded-pill bg-cardbg p-1">
            <button
              type="button"
              onClick={() => {
                setRoleTab('coordinator')
                setPin('0000')
                setError(null)
              }}
              className={`min-h-[40px] rounded-pill text-xs font-semibold transition ${
                roleTab === 'coordinator' ? 'bg-forest text-offwhite' : 'text-ink hover:bg-white'
              }`}
            >
              {t.auth.coordinatorTab}
            </button>
            <button
              type="button"
              onClick={() => {
                setRoleTab('farmer')
                setPin('1234')
                setError(null)
              }}
              className={`min-h-[40px] rounded-pill text-xs font-semibold transition ${
                roleTab === 'farmer' ? 'bg-forest text-offwhite' : 'text-ink hover:bg-white'
              }`}
            >
              {t.auth.farmerTab}
            </button>
          </div>

          <form onSubmit={handlePinLogin} className="mt-5 space-y-4">
            {roleTab === 'farmer' && (
              <label className="block">
                <span className="text-xs font-semibold text-ink">{t.auth.selectFarmer}</span>
                <select
                  value={selectedFarmerId}
                  onChange={(e) => setSelectedFarmerId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2.5 text-sm text-ink"
                >
                  {farmers.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.plot_id ? `${f.plot_id} · ` : ''}
                      {f.name}
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label className="block">
              <span className="text-xs font-semibold text-ink">{t.auth.pinLabel}</span>
              <input
                type="password"
                inputMode="numeric"
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                className="mt-1 w-full rounded-xl border border-line px-3 py-2.5 text-sm text-ink"
              />
              <span className="mt-1 block text-[11px] text-muted">
                {roleTab === 'coordinator' ? t.auth.coordinatorPinHint : t.auth.farmerPinHint}
              </span>
            </label>

            {error && (
              <div className="rounded-xl border border-clayred/40 bg-clayred/10 px-3 py-2 text-xs font-semibold text-clayred">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="min-h-[44px] w-full rounded-pill bg-forest px-5 text-sm font-semibold text-offwhite transition hover:opacity-95 disabled:opacity-60"
            >
              {loading ? t.common.loading : t.auth.signInBtn}
            </button>
          </form>

          <div className="mt-4 border-t border-line pt-4 space-y-2">
            <button
              type="button"
              disabled={loading}
              onClick={() =>
                handleDemoSwitch(
                  roleTab === 'coordinator' ? 'COORD-1' : selectedFarmerId,
                  roleTab === 'coordinator' ? 'dashboard' : 'farmer',
                )
              }
              className="min-h-[42px] w-full rounded-pill border border-forest/40 bg-forest/5 px-4 text-xs font-semibold text-forest hover:bg-forest/10"
            >
              {roleTab === 'coordinator' ? t.auth.oneTapCoord : t.auth.oneTapFarmer}
            </button>

            <button
              type="button"
              onClick={() => onContinue('dashboard')}
              className="min-h-[40px] w-full rounded-pill border border-line px-4 text-xs font-semibold text-muted hover:text-ink"
            >
              {t.auth.continueDemo}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
