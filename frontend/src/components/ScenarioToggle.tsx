import { useI18n } from '../i18n'

export type ScenarioKey = 'normal' | 'shortage' | 'cut'

interface ScenarioToggleProps {
  scenario: ScenarioKey
  disabled?: boolean
  onPick: (sc: ScenarioKey) => void
  variant?: 'hero' | 'light'
}

export function ScenarioToggle({
  scenario,
  disabled = false,
  onPick,
  variant = 'hero',
}: ScenarioToggleProps) {
  const { t } = useI18n()

  const containerCls =
    variant === 'hero'
      ? 'flex flex-wrap gap-2 rounded-pill bg-white/10 p-2'
      : 'flex flex-wrap gap-2 rounded-pill border border-line bg-cardbg p-1.5'

  return (
    <div role="group" aria-label={t.hero.scenarioLabel} className={containerCls}>
      {(['normal', 'shortage', 'cut'] as const).map((sc) => {
        const active = scenario === sc
        const btnCls =
          variant === 'hero'
            ? active
              ? 'bg-offwhite text-forest'
              : 'bg-transparent text-offwhite hover:bg-white/10'
            : active
              ? 'bg-forest text-offwhite'
              : 'bg-transparent text-ink hover:bg-white'

        return (
          <button
            key={sc}
            type="button"
            aria-pressed={active}
            disabled={disabled}
            onClick={() => onPick(sc)}
            className={`min-h-[44px] rounded-pill px-5 text-sm font-semibold transition ${btnCls}`}
          >
            {t.hero.scenarios[sc]}
          </button>
        )
      })}
    </div>
  )
}
