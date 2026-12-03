import { useState } from 'react'
import { resetDemo } from '../api/client'
import { useI18n } from '../i18n'

interface AboutProps {
  onResetDone: () => Promise<void>
}

export function About({ onResetDone }: AboutProps) {
  const { t } = useI18n()
  const [resetting, setResetting] = useState(false)
  const [resetMsg, setResetMsg] = useState(false)

  const handleReset = async () => {
    setResetting(true)
    setResetMsg(false)
    try {
      await resetDemo()
      await onResetDone()
      setResetMsg(true)
    } finally {
      setResetting(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1000px] px-4 py-10 sm:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-display text-3xl font-bold text-ink sm:text-4xl">
          {t.about.title}
        </h1>
        <button
          type="button"
          disabled={resetting}
          onClick={handleReset}
          className="min-h-[44px] rounded-pill border border-forest bg-white px-5 text-sm font-semibold text-forest transition hover:bg-forest hover:text-offwhite"
        >
          {resetting ? t.common.loading : t.honesty.resetDemo}
        </button>
      </div>

      {resetMsg && (
        <p className="mt-3 text-sm font-semibold text-tealwater">{t.honesty.resetDone}</p>
      )}

      <p className="mt-4 text-base text-muted">{t.about.summary}</p>

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        <div className="rounded-card border border-line bg-white p-6">
          <h2 className="font-display text-2xl font-bold text-ink">{t.about.limitsTitle}</h2>
          <ul className="mt-4 list-disc space-y-2.5 pl-5 text-sm text-muted">
            {t.about.limits.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="rounded-card border border-line bg-white p-6">
          <h2 className="font-display text-2xl font-bold text-ink">{t.about.relatedTitle}</h2>
          <div className="mt-4 space-y-3">
            {t.about.related.map((r, i) => (
              <div key={i} className="rounded-2xl bg-cardbg p-4">
                <div className="font-semibold text-ink">{r.name}</div>
                <p className="mt-1 text-xs text-muted">{r.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
