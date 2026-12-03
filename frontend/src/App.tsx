import { useEffect, useState } from 'react'

type Lang = 'en' | 'kn'

const STRINGS: Record<Lang, { tagline: string; statusLabel: string }> = {
  en: {
    tagline: 'Six farmers. One borewell. A fair turn for every field.',
    statusLabel: 'Backend status',
  },
  kn: {
    // needs native review
    tagline: 'ಆರು ರೈತರು. ಒಂದು ಬೋರ್‌ವೆಲ್. ಪ್ರತಿ ಹೊಲಕ್ಕೂ ನ್ಯಾಯವಾದ ಪಾಳಿ.',
    statusLabel: 'ಸರ್ವರ್ ಸ್ಥಿತಿ',
  },
}

export default function App() {
  const [lang, setLang] = useState<Lang>('en')
  const [health, setHealth] = useState<string>('checking...')

  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data) => setHealth(data.status ?? 'unknown'))
      .catch(() => setHealth('offline'))
  }, [])

  return (
    <div className="min-h-screen bg-offwhite text-ink">
      <header className="bg-forest text-offwhite">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold">NeerNeeti</span>
            <span className="font-kn text-sm opacity-80">ನೀರುನೀತಿ</span>
          </div>

          <button
            type="button"
            aria-pressed={lang === 'kn'}
            onClick={() => setLang((prev) => (prev === 'en' ? 'kn' : 'en'))}
            className="min-h-[44px] rounded-pill bg-offwhite px-5 text-sm font-semibold text-forest transition hover:opacity-90"
          >
            {lang === 'en' ? 'ಕನ್ನಡ' : 'English'}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-16">
        <div className="rounded-card border border-line bg-cardbg p-8">
          <h1 className="font-display text-4xl font-extrabold text-forest">
            NeerNeeti <span className="font-kn text-2xl font-semibold text-muted">ನೀರುನೀತಿ</span>
          </h1>
          <p className="mt-4 text-lg text-muted">{STRINGS[lang].tagline}</p>
          <p className="mt-6 text-sm text-muted">
            {STRINGS[lang].statusLabel}: <span className="font-semibold text-ink">{health}</span>
          </p>
        </div>
      </main>
    </div>
  )
}
