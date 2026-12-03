import { useState } from 'react'
import type { AuthUser } from '../api/client'
import nnLogo from '../assets/nn-logo.png'
import type { WsStatus } from '../hooks/useWebSocketSync'
import { useI18n } from '../i18n'

export type RouteKey =
  | 'dashboard'
  | 'land'
  | 'soil'
  | 'crops'
  | 'water'
  | 'climate'
  | 'services'
  | 'reports'
  | 'settings'
  | 'map'
  | 'ledger'
  | 'field'
  | 'farmer'
  | 'share'
  | 'about'
  | 'sabha'
  | 'login'

interface TopNavProps {
  route: RouteKey
  onNavigate: (r: RouteKey) => void
  onHero?: boolean
  wsStatus?: WsStatus
  authUser?: AuthUser | null
}

export function TopNav({
  route,
  onNavigate,
  wsStatus = 'offline',
  authUser = null,
}: TopNavProps) {
  const { lang, toggleLang, t } = useI18n()
  const [mobileOpen, setMobileOpen] = useState(false)

  const coreLinks: { key: RouteKey; label: string; icon: string; aliases?: RouteKey[] }[] = [
    { key: 'dashboard', label: t.vm.nav.overview, icon: '⊞' },
    { key: 'land', label: t.vm.nav.land, icon: '🗺' },
    { key: 'soil', label: t.vm.nav.soil, icon: '🌱' },
    { key: 'crops', label: t.vm.nav.crops, icon: '🌾' },
    { key: 'water', label: t.vm.nav.water, icon: '💧', aliases: ['sabha'] },
    { key: 'climate', label: t.vm.nav.climate, icon: '☁' },
    { key: 'services', label: t.vm.nav.services, icon: '🤝' },
    { key: 'reports', label: t.vm.nav.reports, icon: '📊', aliases: ['ledger'] },
    { key: 'settings', label: t.vm.nav.settings, icon: '⚙', aliases: ['login'] },
  ]

  const quickLinks: { key: RouteKey; label: string }[] = [
    { key: 'map', label: t.nav.map },
    { key: 'field', label: t.nav.field },
    { key: 'farmer', label: t.nav.farmer },
    { key: 'share', label: t.nav.share },
    { key: 'about', label: t.nav.about },
  ]

  const wsDot =
    wsStatus === 'live'
      ? 'bg-emerald-400'
      : wsStatus === 'reconnecting'
        ? 'bg-amber-300'
        : 'bg-rose-400'

  const handleNav = (k: RouteKey) => {
    setMobileOpen(false)
    onNavigate(k)
  }

  return (
    <>
      {/* Mobile Top Header */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-[#243D32] bg-[#16241F] px-4 py-3 text-[#E2E8F0] lg:hidden">
        <button
          type="button"
          onClick={() => handleNav('dashboard')}
          className="flex items-center gap-2.5 text-left"
        >
          <img
            src={nnLogo}
            alt="Vasudha Mithra"
            className="h-8 w-8 rounded-lg border border-white/20 object-cover"
          />
          <span className="font-display text-lg font-bold text-white">{t.vm.brand}</span>
        </button>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#243D32] bg-[#22382F] px-2.5 py-1 text-[11px] font-medium">
            <span className={`h-2 w-2 rounded-full ${wsDot}`} />
            <span>{t.auth.liveSync[wsStatus]}</span>
          </span>
          <button
            type="button"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((v) => !v)}
            className="rounded-lg border border-[#243D32] bg-[#22382F] px-3 py-1.5 text-xs font-semibold text-white"
          >
            {mobileOpen ? '✕' : '☰'}
          </button>
        </div>
      </header>

      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
        />
      )}

      {/* Fixed VasudhaMithra Dark-Forest Left Sidebar (260px) */}
      <aside
        aria-label="Primary"
        className={`fixed left-0 top-0 z-50 flex h-screen w-[260px] flex-col border-r border-[#243D32] bg-[#16241F] text-[#E2E8F0] transition-transform lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="border-b border-[#243D32] px-5 py-4">
          <button
            type="button"
            onClick={() => handleNav('dashboard')}
            className="flex w-full items-center gap-3 text-left"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#16241F] p-0.5 shadow ring-1 ring-white/20">
              <img
                src={nnLogo}
                alt="Vasudha Mithra"
                className="h-full w-full rounded-md object-cover"
              />
            </div>
            <div>
              <div className="font-display text-lg font-bold leading-tight text-white">
                {t.vm.brand}
              </div>
              <div className="font-kn text-[11px] font-medium text-[#8FA396]">{t.vm.brandKn}</div>
            </div>
          </button>
          <p className="mt-2 text-[10px] tracking-wide text-[#8FA396]">{t.vm.tagline}</p>
        </div>

        {/* Scrollable Navigation */}
        <div className="flex-1 overflow-y-auto px-3 py-4">
          <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-widest text-[#637C6F]">
            OPERATIONS
          </div>
          <div className="space-y-1">
            {coreLinks.map((l) => {
              const active = route === l.key || (l.aliases?.includes(route) ?? false)
              return (
                <button
                  key={l.key}
                  type="button"
                  onClick={() => handleNav(l.key)}
                  aria-current={active ? 'page' : undefined}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-[13px] transition ${
                    active
                      ? 'border border-[#243D32] bg-[#2D4A3E] font-semibold text-white'
                      : 'font-medium text-[#8FA396] hover:bg-[#22382F] hover:text-white'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <span className="text-xs opacity-80">{l.icon}</span>
                    <span>{l.label}</span>
                  </span>
                  {l.key === 'dashboard' && (
                    <span className="rounded-full bg-[#D9714B] px-2 py-0.5 text-[10px] font-bold text-white">
                      {t.auth.liveSync[wsStatus]}
                    </span>
                  )}
                </button>
              )
            })}
          </div>

          <div className="mt-5 px-3 pb-2 text-[10px] font-semibold uppercase tracking-widest text-[#637C6F]">
            WATER &amp; FIELD
          </div>
          <div className="space-y-1">
            {quickLinks.map((l) => {
              const active = route === l.key
              return (
                <button
                  key={l.key}
                  type="button"
                  onClick={() => handleNav(l.key)}
                  aria-current={active ? 'page' : undefined}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-1.5 text-left text-xs transition ${
                    active
                      ? 'bg-[#2D4A3E] font-semibold text-white'
                      : 'font-medium text-[#8FA396] hover:bg-[#22382F] hover:text-white'
                  }`}
                >
                  <span>{l.label}</span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Bottom Status & Actions */}
        <div className="border-t border-[#243D32] bg-[#16241F] p-3 space-y-2">
          <button
            type="button"
            onClick={() => handleNav('sabha')}
            className="w-full rounded-lg bg-[#D9714B] px-3 py-2.5 text-xs font-semibold text-white transition hover:bg-[#C25F39]"
          >
            {t.nav.sabha}
          </button>

          <div className="grid grid-cols-2 gap-1.5">
            <button
              type="button"
              onClick={() => handleNav('login')}
              className="truncate rounded-lg border border-[#243D32] bg-[#22382F] px-2.5 py-2 text-[11px] font-semibold text-[#E2E8F0] hover:bg-[#2D4A3E]"
            >
              {authUser
                ? authUser.role === 'coordinator'
                  ? t.auth.coordinatorBadge
                  : authUser.name
                : t.auth.signInLink}
            </button>
            <button
              type="button"
              aria-pressed={lang === 'kn'}
              onClick={toggleLang}
              className="rounded-lg border border-[#243D32] bg-[#22382F] px-2.5 py-2 text-[11px] font-semibold text-[#E2E8F0] hover:bg-[#2D4A3E]"
            >
              {lang === 'en' ? 'ಕನ್ನಡ' : 'English'}
            </button>
          </div>

          <div className="flex items-center justify-between rounded-lg border border-[#243D32] bg-[#22382F] px-3 py-2 text-[11px]">
            <span className="flex items-center gap-1.5 font-semibold text-[#E2E8F0]">
              <span className={`h-2 w-2 rounded-full ${wsDot}`} />
              <span>Systems operational</span>
            </span>
            <span className="text-[#8FA396]">Local</span>
          </div>
        </div>
      </aside>
    </>
  )
}
