import { useState } from 'react'
import { TopNav, type RouteKey } from './components/TopNav'
import { useI18n } from './i18n'
import { Dashboard } from './pages/Dashboard'

export default function App() {
  const [route, setRoute] = useState<RouteKey>('dashboard')
  const { t } = useI18n()

  if (route === 'dashboard') {
    return <Dashboard route={route} onNavigate={setRoute} />
  }

  return (
    <div className="min-h-screen bg-offwhite text-ink">
      <div className="bg-forest">
        <TopNav route={route} onNavigate={setRoute} />
      </div>
      <main className="mx-auto max-w-[1240px] px-4 py-16 sm:px-8">
        <div className="rounded-card border border-line bg-white p-8 text-center">
          <h1 className="font-display text-3xl font-bold text-forest">{t.nav[route]}</h1>
          <p className="mt-3 text-muted">{t.common.comingSoon}</p>
        </div>
      </main>
    </div>
  )
}
