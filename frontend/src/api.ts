export type Meta = {
  cities: string[]
  week_min: number
  week_max: number
  groups: string[]
  clean_meta: Record<string, number>
}

export type Filters = {
  cities: string[]
  band: 'all' | 'night' | 'day'
  groups: string[]
  weekMin: number
  weekMax: number
}

export type Overview = {
  orders: number
  gmv: number
  aov: number
  cm_per_order: number
  on_time_rate: number
  customers: number
  repeat_rate: number
}

export type NightDayRow = {
  band: string
  orders: number
  cm_per_order: number
  night_store_cost: number
  total_cm: number
  zero_order_store_nights: number
}

export type CityRow = {
  city: string
  night_orders: number
  night_cm_per_order: number
  day_orders: number
  day_cm_per_order: number
}

export type HourRow = { hour: number; orders: number; cm_per_order: number; cm_total: number }
export type StoreRow = { store_id: string; orders: number; cm_total: number; cm_per_order: number }

export type ExpRow = {
  metric: string
  free: number | null
  control: number | null
  p_value: number | null
  lift_pct: number | null
  free_ci95: string | null
  control_ci95: string | null
}

export type NoveltyRow = { week: number; control: number; free_delivery: number }
export type BalanceRow = { experiment_group: string; [city: string]: number | string }
export type DaytimeRow = {
  night_buyer: boolean
  day_orders: number
  day_users: number
  day_gmv: number
  day_orders_per_user: number
  label: string
}
export type ForecastRow = { ist_date: string; forecast_night_orders: number }
export type AuditRow = {
  issue: string
  affected_rows: number
  fix: string
  before_count: number
  after_count: number
}
export type QuestionRow = { no: number; question: string; sql: string; answer: unknown }
export type AskResult = { columns: string[]; rows: Record<string, unknown>[]; hint: boolean }

async function j<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return (await res.json()) as T
}

function filterQuery(f?: Filters): string {
  if (!f) return ''
  const p = new URLSearchParams()
  if (f.cities.length) p.set('cities', f.cities.join(','))
  if (f.band !== 'all') p.set('band', f.band)
  if (f.groups.length) p.set('groups', f.groups.join(','))
  p.set('week_min', String(f.weekMin))
  p.set('week_max', String(f.weekMax))
  return p.toString()
}

const q = (base: string, f?: Filters) => {
  const s = filterQuery(f)
  return s ? `${base}?${s}` : base
}

export const api = {
  meta: () => j<Meta>('/api/meta'),
  overview: (f: Filters) => j<Overview>(q('/api/overview', f)),
  nightDay: (f?: Filters) => j<NightDayRow[]>(q('/api/margin/night-day', f)),
  byCity: (f?: Filters) => j<CityRow[]>(q('/api/margin/by-city', f)),
  byHour: (f: Filters) => j<HourRow[]>(q('/api/margin/by-hour', f)),
  stores: (f: Filters) => j<StoreRow[]>(q('/api/stores', f)),
  expResults: () => j<ExpRow[]>('/api/experiment/results'),
  novelty: () => j<NoveltyRow[]>('/api/experiment/novelty'),
  balance: () => j<BalanceRow[]>('/api/experiment/balance'),
  daytime: () => j<DaytimeRow[]>('/api/bonus/daytime'),
  forecast: () => j<ForecastRow[]>('/api/bonus/forecast'),
  audit: () => j<AuditRow[]>('/api/quality/audit'),
  questions: () => j<QuestionRow[]>('/api/questions'),
  ask: (q: string) => j<AskResult>(`/api/ask?q=${encodeURIComponent(q)}`),
}
