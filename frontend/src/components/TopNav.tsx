import { useI18n } from '../i18n'

export type RouteKey = 'dashboard' | 'map' | 'ledger' | 'field' | 'farmer' | 'share' | 'about' | 'sabha'

interface TopNavProps {
  route: RouteKey
  onNavigate: (r: RouteKey) => void
  onHero?: boolean
}

export function TopNav({ route, onNavigate, onHero = false }: TopNavProps) {
  const { lang, toggleLang, t } = useI18n()

  const links: { key: RouteKey; label: string }[] = [
    { key: 'dashboard', label: t.nav.dashboard },
    { key: 'map', label: t.nav.map },
    { key: 'ledger', label: t.nav.ledger },
    { key: 'field', label: t.nav.field },
    { key: 'farmer', label: t.nav.farmer },
    { key: 'share', label: t.nav.share },
    { key: 'about', label: t.nav.about },
  ]

  return (
    <nav
      aria-label="Primary"
      className={`mx-auto flex max-w-[1240px] flex-wrap items-center gap-3 px-4 py-4 sm:gap-5 sm:px-8 ${
        onHero ? 'text-offwhite' : 'bg-forest text-offwhite'
      }`}
    >
      <button
        type="button"
        onClick={() => onNavigate('dashboard')}
        className="mr-auto flex min-h-[44px] items-baseline gap-2 text-left font-display text-2xl font-bold"
      >
        <span>{t.brand}</span>
        <span className="font-kn text-sm font-normal opacity-80">{t.brandKn}</span>
      </button>

      <div className="flex flex-wrap items-center gap-1 sm:gap-2">
        {links.map((l) => (
          <button
            key={l.key}
            type="button"
            onClick={() => onNavigate(l.key)}
            aria-current={route === l.key ? 'page' : undefined}
            className={`min-h-[44px] rounded-pill px-3.5 text-sm font-medium transition ${
              route === l.key
                ? 'bg-white/15 font-semibold text-offwhite'
                : 'text-offwhite/85 hover:bg-white/10 hover:text-offwhite'
            }`}
          >
            {l.label}
          </button>
        ))}

        <button
          type="button"
          onClick={() => onNavigate('sabha')}
          className="min-h-[44px] rounded-pill bg-offwhite px-5 text-sm font-semibold text-forest transition hover:opacity-90"
        >
          {t.nav.sabha}
        </button>

        <button
          type="button"
          aria-pressed={lang === 'kn'}
          onClick={toggleLang}
          className="min-h-[44px] rounded-pill border border-offwhite/40 px-4 text-sm font-semibold text-offwhite transition hover:bg-white/10"
        >
          {lang === 'en' ? 'ಕನ್ನಡ' : 'English'}
        </button>
      </div>
    </nav>
  )
}
