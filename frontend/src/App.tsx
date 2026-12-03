import { useCallback, useEffect, useState } from 'react'
import {
  createPlan,
  fetchMe,
  getPlan,
  replanPlan,
  type AuthUser,
  type PlanResponse,
} from './api/client'
import { AddFarmerModal } from './components/AddFarmerModal'
import type { ScenarioKey } from './components/ScenarioToggle'
import { TopNav, type RouteKey } from './components/TopNav'
import { DEMO_SCENARIOS } from './constants/scenarios'
import { useWebSocketSync, type RealtimeEvent } from './hooks/useWebSocketSync'
import { useI18n } from './i18n'
import { Dashboard } from './pages/Dashboard'
import { About } from './pages/About'
import { BhoomiLand } from './pages/BhoomiLand'
import { FarmerView } from './pages/FarmerView'
import { FasalCrops } from './pages/FasalCrops'
import { FieldUpdate } from './pages/FieldUpdate'
import { LandMap } from './pages/LandMap'
import { Ledger } from './pages/Ledger'
import { Login } from './pages/Login'
import { MridaSoil } from './pages/MridaSoil'
import { RituClimate } from './pages/RituClimate'
import { SabhaMode } from './pages/SabhaMode'
import { SahayServices } from './pages/SahayServices'
import { SettingsPage } from './pages/SettingsPage'
import { ShareCard } from './pages/ShareCard'

function initialRouteFromPath(): RouteKey {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  if (path === '/land') return 'land'
  if (path === '/soil') return 'soil'
  if (path === '/crops') return 'crops'
  if (path === '/water') return 'water'
  if (path === '/climate') return 'climate'
  if (path === '/services') return 'services'
  if (path === '/reports') return 'reports'
  if (path === '/settings') return 'settings'
  if (path === '/map') return 'map'
  if (path === '/login') return 'login'
  if (path === '/ledger') return 'ledger'
  if (path === '/field') return 'field'
  if (path === '/farmer') return 'farmer'
  if (path === '/share') return 'share'
  if (path === '/about') return 'about'
  if (path === '/sabha') return 'sabha'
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
  const [authUser, setAuthUser] = useState<AuthUser | null>(null)
  const [addFarmerOpen, setAddFarmerOpen] = useState(false)
  const { t } = useI18n()

  const refreshPlan = useCallback(async () => {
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
  }, [t.common.error])

  const syncCurrentPlan = useCallback(
    async (planId: number) => {
      try {
        const updated = await getPlan(planId)
        setPlan(updated)
      } catch {
        // Fallback to full refresh if plan fetch fails
      }
    },
    [],
  )

  const handleRealtimeEvent = useCallback(
    (evt: RealtimeEvent) => {
      if (
        evt.event_type === 'sabha.vote_submitted' ||
        evt.event_type === 'sabha.quorum_reached' ||
        evt.event_type === 'sabha.decision_confirmed'
      ) {
        const pid = Number(evt.payload?.plan_id) || plan?.id
        if (pid) syncCurrentPlan(pid)
        return
      }
      if (evt.event_type === 'allocation.replanned') {
        const pid = Number(evt.payload?.plan_id)
        if (pid) syncCurrentPlan(pid)
        return
      }
      if (
        evt.event_type === 'farmer.created' ||
        evt.event_type === 'farmer.updated' ||
        evt.event_type === 'farmer.deactivated' ||
        evt.event_type === 'field.update_submitted' ||
        evt.event_type === 'settings.updated' ||
        evt.event_type === 'resync_required'
      ) {
        refreshPlan()
      }
    },
    [plan?.id, refreshPlan, syncCurrentPlan],
  )

  const { wsStatus } = useWebSocketSync(handleRealtimeEvent)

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
    fetchMe()
      .then((me) => setAuthUser(me.user))
      .catch(() => {})
    const onPopState = () => setRoute(initialRouteFromPath())
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  const navigate = (next: RouteKey) => {
    setRoute(next)
    const targetPath = next === 'dashboard' ? '/' : `/${next}`
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, '', targetPath)
    }
  }

  if (route === 'dashboard' || route === 'water') {
    return (
      <div className="min-h-screen bg-[#F7F5EF] text-[#16241F] md:pl-[260px]">
        <TopNav route={route} onNavigate={navigate} wsStatus={wsStatus} authUser={authUser} />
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
          wsStatus={wsStatus}
          authUser={authUser}
          onOpenAddFarmer={() => setAddFarmerOpen(true)}
        />
        <AddFarmerModal
          open={addFarmerOpen}
          onClose={() => setAddFarmerOpen(false)}
          onCreated={refreshPlan}
        />
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-[#F7F5EF] text-[#16241F] md:pl-[260px]">
      <TopNav route={route} onNavigate={navigate} wsStatus={wsStatus} authUser={authUser} />
      <main>
        {route === 'land' && <BhoomiLand onNavigate={navigate} onPlanDataChanged={refreshPlan} />}
        {route === 'soil' && (
          <MridaSoil
            plots={plan?.plots ?? []}
            onPlanDataChanged={refreshPlan}
            onGoWater={() => navigate('water')}
          />
        )}
        {route === 'crops' && <FasalCrops plots={plan?.plots ?? []} />}
        {route === 'climate' && <RituClimate plan={plan} />}
        {route === 'services' && (
          <>
            <SahayServices
              authUser={authUser}
              onNavigate={navigate}
              onOpenAddFarmer={() => setAddFarmerOpen(true)}
              onFarmersChanged={refreshPlan}
            />
            <AddFarmerModal
              open={addFarmerOpen}
              onClose={() => setAddFarmerOpen(false)}
              onCreated={refreshPlan}
            />
          </>
        )}
        {route === 'reports' && <Ledger onPlanDataChanged={refreshPlan} />}
        {route === 'settings' && (
          <SettingsPage authUser={authUser} onNavigate={navigate} onResetDone={refreshPlan} />
        )}
        {route === 'login' && (
          <Login
            authUser={authUser}
            onAuthenticated={setAuthUser}
            onContinue={(target) => navigate(target)}
          />
        )}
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
        {route === 'farmer' && (
          <FarmerView
            plan={plan}
            authUser={authUser}
            onVoteSubmitted={() => {
              if (plan?.id) syncCurrentPlan(plan.id)
            }}
          />
        )}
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
