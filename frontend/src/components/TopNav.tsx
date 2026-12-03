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
  onHero = false,
  wsStatus = 'offline',
  authUser = null,
}: TopNavProps) {
  const { lang, toggleLang, t } = useI18n()
  const [mobileOpen, setMobileOpen] = useState(false)

  const links: { key: RouteKey; label: string; aliases?: RouteKey[] }[] = [
    { key: 'dashboard', label: t.vm.nav.overview },
    { key: 'land', label: t.vm.nav.land, aliases: ['map'] },
    { key: 'soil', label: t.vm.nav.soil, aliases: ['field'] },
    { key: 'crops', label: t.vm.nav.crops },
    { key: 'water', label: t.vm.nav.water, aliases: ['sabha'] },
    { key: 'farmer', label: t.nav.farmer },
    { key: 'share', label: t.nav.share },
    { key: 'climate', label: t.vm.nav.climate },
    { key: 'services', label: t.vm.nav.services },
    { key: 'reports', label: t.vm.nav.reports, aliases: ['ledger'] },
    { key: 'settings', label: t.vm.nav.settings, aliases: ['login'] },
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
    <header className={onHero ? 'text-offwhite' : 'bg-forest text-offwhite'}>
      <nav
        aria-label="Primary"
        className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-3 px-4 py-3.5 sm:px-8"
      >
        <button
          type="button"
          onClick={() => handleNav('dashboard')}
          className="mr-auto flex min-h-[44px] items-center gap-2.5 text-left"
        >
          <img
            src={nnLogo}
            alt="Vasudha Mithra"
            className="h-9 w-9 rounded-lg border border-white/25 object-cover"
          />
          <span>
            <span className="block font-display text-lg font-extrabold tracking-tight sm:text-xl">
              {t.vm.brand}{' '}
              <span className="font-kn text-xs font-normal opacity-80">{t.vm.brandKn}</span>
            </span>
            <span className="hidden text-[11px] text-offwhite/75 sm:block">{t.vm.tagline}</span>
          </span>
        </button>

        <div className="flex flex-wrap items-center gap-1.5">
          <span
            title={t.auth.liveSync[wsStatus]}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-pill border border-white/20 bg-white/10 px-3 text-xs font-medium text-offwhite"
          >
            <span className={`h-2 w-2 rounded-full ${wsDot}`} />
            <span>{t.auth.liveSync[wsStatus]}</span>
          </span>

          <button
            type="button"
            onClick={() => handleNav('login')}
            className="min-h-[38px] rounded-pill border border-offwhite/35 bg-white/10 px-3 text-xs font-semibold text-offwhite transition hover:bg-white/20"
          >
            {authUser
              ? authUser.role === 'coordinator'
                ? t.auth.coordinatorBadge
                : `${t.auth.farmerBadge}: ${authUser.name}`
              : t.auth.signInLink}
          </button>

          <button
            type="button"
            onClick={() => handleNav('sabha')}
            className="min-h-[38px] rounded-pill bg-offwhite px-4 text-xs font-semibold text-forest transition hover:opacity-90"
          >
            {t.nav.sabha}
          </button>

          <button
            type="button"
            aria-pressed={lang === 'kn'}
            onClick={toggleLang}
            className="min-h-[38px] rounded-pill border border-offwhite/40 px-3 text-xs font-semibold text-offwhite transition hover:bg-white/10"
          >
            {lang === 'en' ? 'ಕನ್ನಡ' : 'English'}
          </button>

          <button
            type="button"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((v) => !v)}
            className="min-h-[38px] rounded-pill border border-white/25 px-3 text-xs font-semibold text-offwhite lg:hidden"
          >
            {mobileOpen ? '✕' : '☰'}
          </button>
        </div>

        <div
          className={`${
            mobileOpen ? 'flex' : 'hidden'
          } w-full flex-wrap items-center gap-1 border-t border-white/15 pt-2.5 lg:flex`}
        >
          {links.map((l) => {
            const active = route === l.key || (l.aliases?.includes(route) ?? false)
            return (
              <button
                key={l.key}
                type="button"
                onClick={() => handleNav(l.key)}
                aria-current={active ? 'page' : undefined}
                className={`min-h-[36px] rounded-pill px-3 text-xs font-medium transition sm:text-sm ${
                  active
                    ? 'bg-white/20 font-semibold text-offwhite'
                    : 'text-offwhite/85 hover:bg-white/10 hover:text-offwhite'
                }`}
              >
                {l.label}
              </button>
            )
          })}
        </div>
      </nav>
    </header>
  )
}
