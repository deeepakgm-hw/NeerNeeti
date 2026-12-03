import { useEffect, useState } from 'react'
import { createPlan, type PlanResponse } from './api/client'
import { TopNav, type RouteKey } from './components/TopNav'
import { useI18n } from './i18n'
import { Dashboard } from './pages/Dashboard'
import { About } from './pages/About'
import { FarmerView } from './pages/FarmerView'
import { FieldUpdate } from './pages/FieldUpdate'
import { Ledger } from './pages/Ledger'
import { SabhaMode } from './pages/SabhaMode'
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
