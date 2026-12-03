export interface NeedBreakdown {
  M: number
  G: number
  C: number
  R: number
  T: number
}

export interface PlotPlan {
  id: string
  farmer: string
  crop_key: string
  crop_en: string
  crop_kn: string
  area_acre: number
  soil_key: string
  stage: string
  dr_mm: number
  raw_mm: number
  taw_mm: number
  demand_L: number
  need: number
  breakdown: NeedBreakdown
  tier: 'Critical' | 'High' | 'Medium' | 'Low'
  nudge: number
  priority: number
  confidence: 'High' | 'Medium' | 'Low'
  reason_en: string
  reason_kn: string
  litres: number
  field_litres?: number
  conveyance_loss_L?: number
  delivery_factor?: number
  distance_m?: number
  is_perennial?: boolean
  lifeline_min_L?: number
  slots: [number, number][]
}

export interface SupplySummary {
  supply_L: number
  stock_L: number
  window_cap_L: number
  total_demand_L: number
  total_allocated_L: number
  covered_pct: number
  pump_rate_lpm: number
  windows: [number, number][]
  pump_hours: number
  fairness_gap_pct: number
  critical_served: number
  critical_total: number
}

export interface Receipt {
  plot: string
  farmer: string
  before_L: number
  after_L: number
  delta_L: number
  cause: string
  text_en: string
  text_kn: string
}

export interface ReplanEvent {
  type: 'shortage' | 'power_cut' | 'pump_derate'
  at_time_min: number
  cause_en: string
  cause_kn: string
}

export interface VoteEntry {
  plot_id: string
  vote: 'none' | 'agree' | 'concern'
  concern: string
}

export interface PlanResponse {
  id: number
  status: 'draft' | 'confirmed'
  created_at: string
  weather_source: 'live' | 'cache' | 'sample'
  et0_today_mm: number
  rain_next_48h_mm: number
  supply_summary: SupplySummary
  plots: PlotPlan[]
  receipts: Receipt[]
  replan_event?: ReplanEvent
  quorum?: number
  agree_count?: number
  tail_end_shield?: boolean
  lifeline_pct?: number
  weights?: Record<keyof NeedBreakdown, number>
  votes?: VoteEntry[]
}

export async function createPlan(ledgerDays: 7 | 14 = 14): Promise<PlanResponse> {
  const res = await fetch('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ledger_days: ledgerDays }),
  })
  if (!res.ok) {
    throw new Error(`Failed to generate plan (${res.status})`)
  }
  return res.json()
}

export async function replanPlan(
  planId: number,
  body: {
    type: 'shortage' | 'power_cut' | 'pump_derate'
    params: Record<string, number>
    at_time_min: number
  },
): Promise<PlanResponse> {
  const res = await fetch(`/api/plan/${planId}/replan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    throw new Error(`Failed to replan (${res.status})`)
  }
  return res.json()
}

export async function getPlan(planId: number): Promise<PlanResponse> {
  const res = await fetch(`/api/plan/${planId}`)
  if (!res.ok) throw new Error(`Failed to load plan (${res.status})`)
  return res.json()
}

export interface LedgerPot {
  plot_id: string
  farmer: string
  crop_key: string
  received_ratio: number
  debt: number
  nudge: number
}

export interface LedgerResponse {
  days: 7 | 14
  nudge_cap: number
  fairness_gap: number
  pots: LedgerPot[]
  daily_strip: { date: string; ratios: Record<string, number> }[]
  deliveries: {
    date: string
    plot_id: string
    requested_L: number
    allocated_L: number
    delivered_L: number
    note: string
  }[]
}

export async function getLedger(days: 7 | 14 = 14): Promise<LedgerResponse> {
  const res = await fetch(`/api/ledger?days=${days}`)
  if (!res.ok) throw new Error(`Failed to load ledger (${res.status})`)
  return res.json()
}

export async function updateSettings(body: {
  nudge_cap?: number
  quorum?: number
  tail_end_shield?: boolean
  lifeline_pct?: number
}): Promise<unknown> {
  const res = await fetch('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`Failed to update settings (${res.status})`)
  return res.json()
}

export async function postSoilUpdate(body: {
  plot_id: string
  choice?: 'crumbles' | 'loose_ball' | 'sticky'
  probe_moisture_pct?: number
}): Promise<{ plot_id: string; dr_mm: number; input_source: string; confidence: string }> {
  const res = await fetch('/api/soil-update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`Failed to save soil update (${res.status})`)
  return res.json()
}

export async function confirmPlan(planId: number, votes: VoteEntry[]): Promise<PlanResponse> {
  const res = await fetch(`/api/plan/${planId}/confirm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ votes }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to confirm plan (${res.status})`)
  }
  return res.json()
}

export async function logDeliveries(
  items: {
    plot_id: string
    requested_L: number
    allocated_L: number
    delivered_L: number
    note: string
  }[],
): Promise<{ status: string; logged: number; date: string }> {
  const res = await fetch('/api/deliveries', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items }),
  })
  if (!res.ok) throw new Error(`Failed to log deliveries (${res.status})`)
  return res.json()
}

export interface BenchmarkMetrics {
  critical_deficit_litre_days: number
  total_deficit_litre_days: number
  critical_need_met_pct: number
  total_need_met_pct: number
  fairness_gap: number
  stress_plot_days: number
  water_beyond_need_L: number
  supply_unused_L: number
}

export interface BenchmarkResults {
  label: string
  deficit_explanation: string
  days: number
  seed: number
  scenarios: Record<
    'normal' | 'shortage' | 'power_cut',
    {
      neerneeti: BenchmarkMetrics
      area_proportional: BenchmarkMetrics
      fixed_rotation: BenchmarkMetrics
    }
  >
}

export async function getBenchmark(): Promise<{ status: string; results: BenchmarkResults | null }> {
  const res = await fetch('/api/benchmark')
  if (!res.ok) throw new Error(`Failed to load benchmark (${res.status})`)
  return res.json()
}

export async function runBenchmarkApi(): Promise<{ status: string; results: BenchmarkResults }> {
  const res = await fetch('/api/benchmark/run', { method: 'POST' })
  if (!res.ok) throw new Error(`Failed to run benchmark (${res.status})`)
  return res.json()
}

export async function resetDemo(): Promise<{ status: string }> {
  const res = await fetch('/api/reset', { method: 'POST' })
  if (!res.ok) throw new Error(`Failed to reset demo data (${res.status})`)
  return res.json()
}

export interface MapPlot {
  id: string
  farmer_id?: string | null
  farmer: string
  crop: string
  crop_en: string
  crop_kn: string
  stage: string
  area_acre: number
  geometry: { type: 'Polygon'; coordinates: number[][][] } | null
  unmapped?: boolean
  centroid: { lat: number; lng: number } | null
  distance_m: number | null
  distance_source?: 'geometry' | 'manual' | 'estimated'
  conveyance_type: 'channel' | 'pipe'
  geometry_source: 'seed' | 'user' | 'unmapped'
  far_from_borewell: boolean
}

export interface MapResponse {
  borewell: { lat: number; lng: number; label: string }
  plots: MapPlot[]
  bounds: [[number, number], [number, number]]
}

export async function getMap(): Promise<MapResponse> {
  const res = await fetch('/api/map')
  if (!res.ok) throw new Error(`Failed to load map (${res.status})`)
  return res.json()
}

export async function updateBorewell(body: {
  lat: number
  lng: number
  label?: string
}): Promise<MapResponse> {
  const res = await fetch('/api/borewell', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`Failed to update borewell (${res.status})`)
  return res.json()
}

export async function createPlot(body: {
  farmer: string
  crop_key: string
  soil_key: string
  stage: string
  area_acre?: number
  geometry?: { type: 'Polygon'; coordinates: number[][][] } | null
  conveyance_type: 'channel' | 'pipe'
  distance_m?: number
  phone?: string
  pin?: string
  notes?: string
}): Promise<MapPlot> {
  const res = await fetch('/api/plots', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to create plot (${res.status})`)
  }
  return res.json()
}

export interface PassbookVerifyResponse {
  valid: boolean
  checked_count: number
  total_count: number
  broken_index: number | null
  broken_id: number | null
  latest_hash: string
  disclaimer: string
}

export async function verifyPassbook(): Promise<PassbookVerifyResponse> {
  const res = await fetch('/api/passbook/verify')
  if (!res.ok) throw new Error(`Failed to verify passbook (${res.status})`)
  return res.json()
}

export async function tamperDemoPassbook(): Promise<{ status: string; row_id: number; plot_id: string }> {
  const res = await fetch('/api/passbook/tamper-demo', { method: 'POST' })
  if (!res.ok) throw new Error(`Failed to simulate tamper (${res.status})`)
  return res.json()
}

export interface AuthUser {
  farmer_id: string
  name: string
  role: 'coordinator' | 'farmer'
  plot_id: string | null
}

export interface AuthMeResponse {
  authenticated: boolean
  user: AuthUser | null
  demo_mode: boolean
}

export interface FarmerItem {
  id: string
  name: string
  phone: string
  role: 'coordinator' | 'farmer'
  status: 'active' | 'inactive'
  notes: string
  plot_id: string | null
  crop_key: string | null
  soil_key: string | null
  stage: string | null
  area_acre: number | null
  distance_m: number | null
  distance_source: string | null
  conveyance_type: 'channel' | 'pipe' | null
  geometry_source: string | null
}

export async function fetchMe(): Promise<AuthMeResponse> {
  const res = await fetch('/api/auth/me')
  if (!res.ok) throw new Error(`Failed to fetch session (${res.status})`)
  return res.json()
}

export async function loginWithPin(farmer_id: string, pin: string): Promise<{ user: AuthUser; token: string }> {
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ farmer_id, pin }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Login failed (${res.status})`)
  }
  return res.json()
}

export async function demoSwitchRole(farmer_id: string): Promise<{ user: AuthUser; token: string }> {
  const res = await fetch('/api/auth/demo-switch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ farmer_id }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Role switch failed (${res.status})`)
  }
  return res.json()
}

export async function logoutSession(): Promise<void> {
  await fetch('/api/auth/logout', { method: 'POST' })
}

export async function fetchFarmers(includeInactive = true): Promise<FarmerItem[]> {
  const res = await fetch(`/api/farmers?include_inactive=${includeInactive}`)
  if (!res.ok) throw new Error(`Failed to fetch farmers (${res.status})`)
  const data = await res.json()
  return data.farmers ?? []
}

export async function updateFarmerStatus(
  farmerId: string,
  status: 'active' | 'inactive',
): Promise<{ status: string; farmer_id: string }> {
  const res = await fetch(`/api/farmers/${farmerId}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to update status (${res.status})`)
  }
  return res.json()
}

export async function submitSingleVote(
  planId: number,
  body: VoteEntry,
): Promise<{ plan_id: number; agree_count: number; quorum: number; quorum_reached: boolean; votes: VoteEntry[] }> {
  const res = await fetch(`/api/plan/${planId}/vote`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to submit vote (${res.status})`)
  }
  return res.json()
}

export interface SoilPhotoAnalyzeResponse {
  photo_id?: number
  quality: {
    ok: boolean
    messages_en: string[]
    messages_kn: string[]
  }
  calibrated: boolean
  wetness: number | null
  class: 'crumbles' | 'loose_ball' | 'sticky' | null
  confidence: string
  dr_mm_preview?: number
  message?: string
}

export async function getSoilPhotoStatus(plotId: string): Promise<{ calibrated: boolean }> {
  const res = await fetch(`/api/soil-photo/plots/${plotId}/status`)
  if (!res.ok) throw new Error(`Failed to fetch photo status (${res.status})`)
  return res.json()
}

export async function calibrateSoilPhoto(
  plotId: string,
  kind: 'dry' | 'wet',
  image: File,
): Promise<{ status: string; calibrated: boolean }> {
  const fd = new FormData()
  fd.append('plot_id', plotId)
  fd.append('kind', kind)
  fd.append('image', image)
  const res = await fetch('/api/soil-photo/calibrate', { method: 'POST', body: fd })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail?.message || err.detail || `Calibration failed (${res.status})`)
  }
  return res.json()
}

export async function analyzeSoilPhoto(
  plotId: string,
  image: File,
): Promise<SoilPhotoAnalyzeResponse> {
  const fd = new FormData()
  fd.append('plot_id', plotId)
  fd.append('image', image)
  const res = await fetch('/api/soil-photo/analyze', { method: 'POST', body: fd })
  if (!res.ok) throw new Error(`Photo analysis failed (${res.status})`)
  return res.json()
}

export async function confirmSoilPhoto(
  photoId: number,
  confirmedClass: 'crumbles' | 'loose_ball' | 'sticky',
): Promise<unknown> {
  const fd = new FormData()
  fd.append('photo_id', String(photoId))
  fd.append('confirmed_class', confirmedClass)
  const res = await fetch('/api/soil-photo/confirm', { method: 'POST', body: fd })
  if (!res.ok) throw new Error(`Confirm photo failed (${res.status})`)
  return res.json()
}

export interface BhoomiLandRecord {
  id: string
  farmer_id: string | null
  plot_id: string | null
  filename: string
  language: string
  ocr_provider: string
  ocr_confidence: number
  raw_text: string
  fields: Record<string, string | null>
  validation: {
    valid?: boolean
    status?: string
    risk_level?: string
    issues?: string[]
  }
  gis_parcel: {
    parcel_id: string
    survey_number: string
    area_gis: number
    source: string
  } | null
  status: string
  verification_token: string | null
  created_at: string
  verified_at: string | null
}

export async function listBhoomiRecords(): Promise<{
  records: BhoomiLandRecord[]
  pending_count: number
  total_count: number
}> {
  const res = await fetch('/api/bhoomi/records')
  if (!res.ok) throw new Error(`Failed to load land records (${res.status})`)
  return res.json()
}

export async function uploadBhoomiDocument(
  file: File,
  language = 'en',
): Promise<{
  id: string
  status: string
  fields: Record<string, string | null>
  ocr: { ok: boolean; provider: string; confidence: number; error?: string }
  audit_hash: string
}> {
  const fd = new FormData()
  fd.append('document', file)
  fd.append('language', language)
  const res = await fetch('/api/bhoomi/upload', { method: 'POST', body: fd })
  if (!res.ok) throw new Error(`Document upload failed (${res.status})`)
  return res.json()
}

export async function verifyBhoomiRecord(
  recordId: string,
  decision: 'VERIFIED' | 'REJECTED',
  fields?: Record<string, string | null>,
): Promise<{ id: string; status: string; verification_token: string | null; audit_hash: string }> {
  const res = await fetch(`/api/bhoomi/records/${recordId}/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, fields }),
  })
  if (!res.ok) throw new Error(`Verification failed (${res.status})`)
  return res.json()
}

export async function checkBhoomiToken(
  recordId: string,
  token: string,
): Promise<{ token_valid: boolean; audit_chain_valid: boolean; status: string }> {
  const res = await fetch(
    `/api/bhoomi/verify/${encodeURIComponent(recordId)}?token=${encodeURIComponent(token)}`,
  )
  if (!res.ok) throw new Error(`Token check failed (${res.status})`)
  return res.json()
}

export async function lookupBhoomiGis(surveyNumber: string): Promise<{
  parcel_id: string
  survey_number: string
  area_gis: number
  source: string
}> {
  const res = await fetch(`/api/bhoomi/gis/${encodeURIComponent(surveyNumber)}`)
  if (!res.ok) throw new Error(`Parcel not found (${res.status})`)
  return res.json()
}

export interface BhoomiStats {
  total_processed: number
  verified_count: number
  pending_review_count: number
  rejected_count: number
  avg_extraction_accuracy: number
  by_district: Record<string, number>
}

export interface BhoomiAuditItem {
  id: number
  record_id: string
  action: string
  payload_json: string
  entry_hash: string
  created_at: string
}

export async function getBhoomiStats(): Promise<BhoomiStats> {
  const res = await fetch('/api/bhoomi/stats')
  if (!res.ok) throw new Error(`Failed to load Bhoomi stats (${res.status})`)
  return res.json()
}

export async function getBhoomiAuditTrail(limit = 15): Promise<BhoomiAuditItem[]> {
  const res = await fetch(`/api/bhoomi/audit-trail?limit=${limit}`)
  if (!res.ok) throw new Error(`Failed to load audit trail (${res.status})`)
  const data = await res.json()
  return data.audit_logs ?? []
}

export async function onboardBhoomiToWater(
  recordId: string,
  body: { crop_key: string; soil_key: string; stage: string; conveyance_type: 'channel' | 'pipe' },
): Promise<{ status: string; plot_id: string; farmer_id: string; farmer: string; area_acre: number }> {
  const res = await fetch(`/api/bhoomi/records/${encodeURIComponent(recordId)}/onboard`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Onboarding failed (${res.status})`)
  }
  return res.json()
}
