import { useEffect, useState } from 'react'
import { createPlan, replanPlan, type PlanResponse } from './api/client'
import type { ScenarioKey } from './components/ScenarioToggle'
import { TopNav, type RouteKey } from './components/TopNav'
import { DEMO_SCENARIOS } from './constants/scenarios'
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
  const [basePlan, setBasePlan] = useState<PlanResponse | null>(null)
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [scenario, setScenario] = useState<ScenarioKey>('normal')
  const [replanning, setReplanning] = useState(false)
  const [replanError, setReplanError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const { t } = useI18n()

  const refreshPlan = async () => {
    setLoading(true)
    setError(null)
    setReplanError(null)
    try {
      const data = await createPlan(14)
      setBasePlan(data)
      setPlan(data)
      setScenario('normal')
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setLoading(false)
    }
  }

  const pickScenario = async (sc: ScenarioKey) => {
    setScenario(sc)
    if (!basePlan) return
    if (sc === 'normal') {
      setPlan(basePlan)
      setReplanError(null)
      return
    }
    setReplanning(true)
    setReplanError(null)
    try {
      const nextPlan =
        sc === 'shortage'
          ? await replanPlan(basePlan.id, {
              type: 'shortage',
              params: { pct: DEMO_SCENARIOS.shortage.pct },
              at_time_min: DEMO_SCENARIOS.shortage.atTimeMin,
            })
          : await replanPlan(basePlan.id, {
              type: 'power_cut',
              params: {
                cut_start_min: DEMO_SCENARIOS.powerCut.cutStartMin,
                cut_end_min: DEMO_SCENARIOS.powerCut.cutEndMin,
              },
              at_time_min: DEMO_SCENARIOS.powerCut.atTimeMin,
            })
      setPlan(nextPlan)
    } catch (err) {
      setReplanError(err instanceof Error ? err.message : t.common.error)
    } finally {
      setReplanning(false)
    }
  }

  useEffect(() => {
    refreshPlan()
  }, [])

  const navigate = (next: RouteKey) => {
    setRoute(next)
    const targetPath = next === 'map' ? '/map' : '/'
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, '', targetPath)
    }
  }

  if (route === 'dashboard') {
    return (
      <Dashboard
        route={route}
        onNavigate={navigate}
        plan={plan}
        scenario={scenario}
        replanning={replanning}
        replanError={replanError}
        onPickScenario={pickScenario}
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
        {route === 'map' && (
          <LandMap
            plan={plan}
            scenario={scenario}
            replanning={replanning}
            replanError={replanError}
            onPickScenario={pickScenario}
            onPlanDataChanged={refreshPlan}
          />
        )}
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
