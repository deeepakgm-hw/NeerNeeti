import { useEffect, useState } from 'react'
import { createPlan, type PlanResponse } from './api/client'
import { TopNav, type RouteKey } from './components/TopNav'
import { useI18n } from './i18n'
import { Dashboard } from './pages/Dashboard'
import { About } from './pages/About'
import { FarmerView } from './pages/FarmerView'
import { FieldUpdate } from './pages/FieldUpdate'
import { LandMap } from './pages/LandMap'
import { Ledger } from './pages/Ledger'
import { SabhaMode } from './pages/SabhaMode'
import { ShareCard } from './pages/ShareCard'

function initialRouteFromPath(): RouteKey {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  if (path === '/map') return 'map'
  return 'dashboard'
}

export default function App() {
  const [route, setRoute] = useState<RouteKey>(initialRouteFromPath)

  const navigate = (next: RouteKey) => {
    setRoute(next)
    const targetPath = next === 'map' ? '/map' : '/'
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, '', targetPath)
    }
  }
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
        onNavigate={navigate}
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
        <TopNav route={route} onNavigate={navigate} />
      </div>
      <main>
        {route === 'map' && <LandMap plan={plan} />}
        {route === 'ledger' && <Ledger onPlanDataChanged={refreshPlan} />}
        {route === 'field' && (
          <FieldUpdate
            plots={plan?.plots ?? []}
            onPlanDataChanged={refreshPlan}
            onGoDashboard={() => navigate('dashboard')}
          />
        )}
        {route === 'farmer' && <FarmerView plan={plan} />}
        {route === 'share' && <ShareCard plan={plan} />}
        {route === 'about' && <About onResetDone={refreshPlan} />}
        {route === 'sabha' && (
          <SabhaMode
            plan={plan}
            onPlanConfirmed={(updated) => setPlan(updated)}
            onDeliveriesLogged={refreshPlan}
          />
        )}
      </main>
    </div>
  )
}
