import { useEffect, useState } from 'react'
import { createPlan, type PlanResponse } from './api/client'
import { TopNav, type RouteKey } from './components/TopNav'
import { useI18n } from './i18n'
import { Dashboard } from './pages/Dashboard'
import { FarmerView } from './pages/FarmerView'
import { FieldUpdate } from './pages/FieldUpdate'
import { Ledger } from './pages/Ledger'
import { ShareCard } from './pages/ShareCard'

export default function App() {
  const [route, setRoute] = useState<RouteKey>('dashboard')
  const [basePlan, setBasePlan] = useState<PlanResponse | null>(null)
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const { t } = useI18n()

  const refreshPlan = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await createPlan(14)
      setBasePlan(data)
      setPlan(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshPlan()
  }, [])

  if (route === 'dashboard') {
    return (
      <Dashboard
        route={route}
        onNavigate={setRoute}
        basePlan={basePlan}
        plan={plan}
        setPlan={setPlan}
        loading={loading}
        error={error}
        onRetry={refreshPlan}
      />
    )
  }

  return (
    <div className="min-h-screen bg-offwhite text-ink">
      <div className="bg-forest">
        <TopNav route={route} onNavigate={setRoute} />
      </div>
      <main>
        {route === 'ledger' && <Ledger onPlanDataChanged={refreshPlan} />}
        {route === 'field' && (
          <FieldUpdate
            plots={plan?.plots ?? []}
            onPlanDataChanged={refreshPlan}
            onGoDashboard={() => setRoute('dashboard')}
          />
        )}
        {route === 'farmer' && <FarmerView plan={plan} />}
        {route === 'share' && <ShareCard plan={plan} />}
        {route === 'sabha' && (
          <div className="mx-auto max-w-[1240px] px-4 py-16 sm:px-8">
            <div className="rounded-card border border-line bg-white p-8 text-center">
              <h1 className="font-display text-3xl font-bold text-forest">{t.nav.sabha}</h1>
              <p className="mt-3 text-muted">{t.common.comingSoon}</p>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
