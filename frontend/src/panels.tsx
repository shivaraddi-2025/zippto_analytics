import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, type Filters, type Meta } from './api'
import {
  C,
  DataTable,
  ErrorBox,
  Loading,
  Panel,
  SectionTitle,
  StatCard,
  inr,
  inr2,
  num,
  pct,
  signed,
  useAsync,
} from './components'
import type { Column } from './components'

const tip = {
  contentStyle: {
    background: 'var(--panel)',
    border: '1px solid var(--border)',
    borderRadius: 12,
    color: 'var(--text)',
    fontSize: 12,
    boxShadow: '0 12px 30px -18px rgba(32,37,30,.45)',
  },
  labelStyle: { color: 'var(--muted)', fontSize: 12, marginBottom: 4 },
  cursor: { fill: 'rgba(128,128,128,0.08)' },
}

function Guard<T>({
  state,
  children,
}: {
  state: { data?: T; error?: string; loading: boolean }
  children: (data: T) => JSX.Element
}) {
  if (state.error) return <ErrorBox message={state.error} />
  if (state.loading || !state.data) return <Loading />
  return children(state.data)
}

function answerText(ans: unknown): string {
  if (Array.isArray(ans)) {
    return ans
      .map((row) =>
        Object.entries(row as Record<string, unknown>)
          .map(([k, v]) => `${k}: ${typeof v === 'number' ? v.toLocaleString('en-IN') : String(v)}`)
          .join('  ·  '),
      )
      .join('   |   ')
  }
  return String(ans ?? '')
}

/* =============================================================== OVERVIEW */
export function OverviewPanel({ filters }: { filters: Filters }) {
  const key = JSON.stringify(filters)
  const overview = useAsync(() => api.overview(filters), [key])
  const nightDay = useAsync(() => api.nightDay(filters), [key])
  const byCity = useAsync(() => api.byCity(filters), [key])
  const byHour = useAsync(() => api.byHour(filters), [key])
  const stores = useAsync(() => api.stores(filters), [key])

  return (
    <>
      <SectionTitle
        n="at a glance"
        title="Your current selection"
        note="These numbers update with the filters in the sidebar."
      />
      <Guard state={overview}>
        {(o) => (
          <div className="grid">
            <StatCard label="Orders" value={num(o.orders)} sub="delivered orders" accent={C.indigo} />
            <StatCard label="Sales (GMV)" value={inr(o.gmv)} sub="before costs" accent={C.blue} />
            <StatCard label="Average order" value={inr(o.aov)} sub="per order" accent={C.teal} />
            <StatCard
              label="Profit / order"
              value={inr2(o.cm_per_order)}
              sub="after rider + packaging"
              accent={o.cm_per_order >= 0 ? C.green : C.red}
            />
            <StatCard label="Repeat customers" value={pct(o.repeat_rate)} sub="ordered 2+ times" accent={C.pink} />
            <StatCard label="Delivered on time" value={pct(o.on_time_rate)} sub="within promise" accent={C.green} />
          </div>
        )}
      </Guard>

      <SectionTitle
        n="1"
        title="Where is the money made — night or day?"
        note="Each bar is the profit (or loss) from a single order. Below zero means that order type loses money."
      />
      <div className="cols cols-hero">
        <Panel>
          <Guard state={nightDay}>
            {(rows) => {
              const cols: Column<any>[] = [
                { key: 'band', label: 'Time of day', render: (r) => (r.band === 'night' ? 'Night' : 'Day') },
                { key: 'orders', label: 'Orders', align: 'right', render: (r) => <span className="mono">{num(r.orders)}</span> },
                {
                  key: 'cm_per_order',
                  label: 'Profit / order',
                  align: 'right',
                  render: (r) => (
                    <span className="mono" style={{ color: r.cm_per_order < 0 ? C.red : C.green }}>
                      {inr2(r.cm_per_order)}
                    </span>
                  ),
                },
                {
                  key: 'total_cm',
                  label: 'Total profit',
                  align: 'right',
                  render: (r) => <span className="mono">{inr(r.total_cm)}</span>,
                },
                {
                  key: 'night_store_cost',
                  label: 'Overnight store cost',
                  align: 'right',
                  render: (r) => <span className="mono">{inr(r.night_store_cost)}</span>,
                },
              ]
              return <DataTable columns={cols} rows={rows} />
            }}
          </Guard>
        </Panel>
        <Panel>
          <Guard state={nightDay}>
            {(rows) => (
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rows.map((r) => ({ ...r, label: r.band === 'night' ? 'Night' : 'Day' }))}>
                    <CartesianGrid stroke={C.grid} vertical={false} />
                    <XAxis dataKey="label" stroke={C.axis} tickLine={false} axisLine={false} />
                    <YAxis stroke={C.axis} tickLine={false} axisLine={false} />
                    <Tooltip {...tip} formatter={(v: number) => inr2(Number(v))} />
                    <Bar dataKey="cm_per_order" name="Profit / order" radius={[7, 7, 0, 0]}>
                      {rows.map((r, i) => (
                        <Cell key={i} fill={r.band === 'night' ? C.indigo : C.teal} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Guard>
        </Panel>
      </div>

      <SectionTitle
        n="2"
        title="Which cities lose the most at night?"
        note="Bars below zero are cities where night orders lose money. The daytime bar is shown for contrast."
        accent={C.teal}
      />
      <Panel>
        <Guard state={byCity}>
          {(rows) => {
            const data = rows.map((r) => ({
              city: r.city,
              Night: Number(r.night_cm_per_order.toFixed(2)),
              Day: Number(r.day_cm_per_order.toFixed(2)),
            }))
            return (
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data}>
                    <CartesianGrid stroke={C.grid} vertical={false} />
                    <XAxis dataKey="city" stroke={C.axis} tickLine={false} axisLine={false} />
                    <YAxis stroke={C.axis} tickLine={false} axisLine={false} />
                    <Tooltip {...tip} formatter={(v: number) => inr2(Number(v))} />
                    <Bar dataKey="Night" fill={C.indigo} radius={[6, 6, 0, 0]} />
                    <Bar dataKey="Day" fill={C.teal} radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )
          }}
        </Guard>
        <div className="legend">
          <span>
            <i className="dot" style={{ background: C.indigo }} /> Night
          </span>
          <span>
            <i className="dot" style={{ background: C.teal }} /> Day
          </span>
        </div>
      </Panel>

      <SectionTitle
        n="3"
        title="Look inside one city"
        note="How orders are spread across the hours of the day, and which stores carry the load."
        accent={C.orange}
      />
      <div className="cols cols-2">
        <Panel>
          <p className="panel-title">Orders by hour of the day</p>
          <Guard state={byHour}>
            {(rows) => (
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rows}>
                    <CartesianGrid stroke={C.grid} vertical={false} />
                    <XAxis dataKey="hour" stroke={C.axis} tickLine={false} axisLine={false} />
                    <YAxis stroke={C.axis} tickLine={false} axisLine={false} />
                    <Tooltip {...tip} formatter={(v: number) => num(Number(v))} />
                    <Bar dataKey="orders" name="Orders" fill={C.blue} radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Guard>
        </Panel>
        <Panel>
          <p className="panel-title">Top stores by orders</p>
          <Guard state={stores}>
            {(rows) => {
              const top = [...rows].sort((a, b) => b.orders - a.orders).slice(0, 12)
              return (
                <div className="chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={top} layout="vertical" margin={{ left: 18 }}>
                      <CartesianGrid stroke={C.grid} horizontal={false} />
                      <XAxis type="number" stroke={C.axis} tickLine={false} axisLine={false} />
                      <YAxis
                        type="category"
                        dataKey="store_id"
                        stroke={C.axis}
                        tickLine={false}
                        axisLine={false}
                        width={92}
                        tickFormatter={(v: string) => (v.length > 12 ? v.slice(0, 12) + '…' : v)}
                      />
                      <Tooltip {...tip} formatter={(v: number) => num(Number(v))} />
                      <Bar dataKey="orders" name="Orders" fill={C.indigo} radius={[0, 5, 5, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )
            }}
          </Guard>
        </Panel>
      </div>
    </>
  )
}

/* ============================================================= EXPERIMENT */
const METRIC_LABELS: Record<string, string> = {
  srm_chi2: 'Was the test fair? (split check)',
  conversion: 'Share of customers who ordered',
  freq_per_user: 'Night orders per customer',
  aov_night: 'Average night order value',
  margin_per_night_order: 'Profit per night order',
}

export function ExperimentPanel() {
  const exp = useAsync(() => api.expResults(), [])
  const novelty = useAsync(() => api.novelty(), [])
  const balance = useAsync(() => api.balance(), [])

  return (
    <>
      <SectionTitle
        n="A/B"
        title="The free-delivery test"
        note="Half of the night customers were given free delivery; the other half (control) were not. This compares the two groups."
        accent={C.pink}
      />
      <Guard state={exp}>
        {(rows) => {
          const get = (m: string) => rows.find((r) => r.metric === m)
          const srm = get('srm_chi2')
          const fq = get('freq_per_user')
          const aov = get('aov_night')
          const mg = get('margin_per_night_order')
          const cols: Column<any>[] = [
            { key: 'metric', label: 'What we measured', render: (r) => METRIC_LABELS[r.metric] ?? r.metric },
            {
              key: 'free',
              label: 'Free delivery',
              align: 'right',
              render: (r) => <span className="mono">{r.free == null ? '—' : Number(r.free).toFixed(4)}</span>,
            },
            {
              key: 'control',
              label: 'Control',
              align: 'right',
              render: (r) => <span className="mono">{r.control == null ? '—' : Number(r.control).toFixed(4)}</span>,
            },
            {
              key: 'lift_pct',
              label: 'Change vs control',
              align: 'right',
              render: (r) =>
                r.lift_pct == null ? (
                  '—'
                ) : (
                  <span className="mono" style={{ color: r.lift_pct >= 0 ? C.green : C.red }}>
                    {signed(r.lift_pct, 2)}
                  </span>
                ),
            },
            {
              key: 'p_value',
              label: 'Chance it is luck',
              align: 'right',
              render: (r) => (
                <span className="mono">{r.p_value == null ? '—' : Number(r.p_value).toExponential(2)}</span>
              ),
            },
          ]
          return (
            <>
              <div className="grid">
                <StatCard
                  label="Was the test fair?"
                  value={srm?.p_value != null ? srm.p_value.toFixed(3) : '—'}
                  sub="split check (want > 0.05)"
                  accent={C.green}
                />
                <StatCard
                  label="Night orders / customer"
                  value={fq?.lift_pct != null ? signed(fq.lift_pct) : '—'}
                  sub="vs control"
                  accent={C.indigo}
                />
                <StatCard
                  label="Average night order value"
                  value={aov?.lift_pct != null ? signed(aov.lift_pct) : '—'}
                  sub="vs control"
                  accent={C.blue}
                />
                <StatCard
                  label="Profit / night order"
                  value={mg?.lift_pct != null ? signed(mg.lift_pct) : '—'}
                  sub="vs control — it fell"
                  accent={C.red}
                />
              </div>
              <Panel>
                <div className="table-wrap">
                  <DataTable columns={cols} rows={rows} />
                </div>
              </Panel>
            </>
          )
        }}
      </Guard>

      <SectionTitle
        n="↘"
        title="Does the free-delivery boost last?"
        note="The gap shrinks week by week — an early 'new toy' effect that fades."
        accent={C.indigo}
      />
      <Panel>
        <Guard state={novelty}>
          {(rows) => (
            <div className="chart-wrap tall">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rows}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="week" stroke={C.axis} tickLine={false} axisLine={false} />
                  <YAxis stroke={C.axis} tickLine={false} axisLine={false} />
                  <Tooltip {...tip} />
                  <Line type="monotone" dataKey="free_delivery" name="Free delivery" stroke={C.indigo} strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="control" name="Control" stroke={C.teal} strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Guard>
        <div className="legend">
          <span>
            <i className="dot" style={{ background: C.indigo }} /> Free delivery
          </span>
          <span>
            <i className="dot" style={{ background: C.teal }} /> Control
          </span>
          <span>Y = night orders per customer</span>
        </div>
      </Panel>

      <SectionTitle
        n="⚖"
        title="Are the two groups spread evenly across cities?"
        note="They should be roughly equal, otherwise the test is unfair."
        accent={C.teal}
      />
      <GuardedBalance state={balance} />
    </>
  )
}

function GuardedBalance({ state }: { state: { data?: any[]; error?: string; loading: boolean } }) {
  return (
    <Guard state={state}>
      {(rows) => {
        const cities = Object.keys(rows[0] ?? {}).filter((k) => k !== 'experiment_group')
        const cols: Column<any>[] = [
          {
            key: 'experiment_group',
            label: 'Customer group',
            render: (r) => (r.experiment_group === 'free_delivery' ? 'Free delivery' : 'Control'),
          },
          ...cities.map((c) => ({
            key: c as any,
            label: c,
            align: 'right' as const,
            render: (r: any) => <span className="mono">{num(r[c])}</span>,
          })),
        ]
        return (
          <Panel>
            <div className="table-wrap">
              <DataTable columns={cols} rows={rows} />
            </div>
          </Panel>
        )
      }}
    </Guard>
  )
}

/* ================================================================ QUALITY */
export function QualityPanel({ meta }: { meta: Meta | undefined }) {
  const audit = useAsync(() => api.audit(), [])
  const m = meta?.clean_meta ?? {}
  return (
    <>
      <SectionTitle
        n="M1"
        title="How we cleaned the data"
        note="Before analysis we removed duplicates, fixed timezones and city names, split out refunds, and kept only delivered orders."
        accent={C.orange}
      />
      <div className="grid">
        <StatCard label="Raw rows read" value={num(m.raw_rows ?? 0)} sub="from the source file" accent={C.indigo} />
        <StatCard label="Duplicates removed" value={num(m.duplicate_rows_removed ?? 0)} sub="same order_id" accent={C.red} />
        <StatCard label="Wrong-timezone rows fixed" value={num(m.utc_rows ?? 0)} sub="UTC → IST" accent={C.orange} />
        <StatCard label="Clean, delivered orders" value={num(m.delivered_orders ?? 0)} sub="used in analysis" accent={C.green} />
        <StatCard label="Refund rows split out" value={num(m.refund_rows ?? 0)} sub="linked, not standalone" accent={C.pink} />
      </div>
      <Guard state={audit}>
        {(rows) => {
          const cols: Column<any>[] = [
            { key: 'issue', label: 'Problem found', render: (r) => r.issue.replace(/_/g, ' ') },
            { key: 'affected_rows', label: 'Rows affected', align: 'right', render: (r) => <span className="mono">{num(r.affected_rows)}</span> },
            { key: 'fix', label: 'How we fixed it' },
            { key: 'before_count', label: 'Rows before', align: 'right', render: (r) => <span className="mono">{num(r.before_count)}</span> },
            { key: 'after_count', label: 'Rows after', align: 'right', render: (r) => <span className="mono">{num(r.after_count)}</span> },
          ]
          return (
            <Panel>
              <div className="table-wrap">
                <DataTable columns={cols} rows={rows} />
              </div>
            </Panel>
          )
        }}
      </Guard>
    </>
  )
}

/* ============================================================== QUESTIONS */
export function QuestionsPanel() {
  const q = useAsync(() => api.questions(), [])
  return (
    <>
      <SectionTitle
        n="12"
        title="The 12 business questions"
        note="Each question from the brief, with its computed answer. Open the box below for the SQL."
        accent={C.blue}
      />
      <Guard state={q}>
        {(rows) => {
          const cols: Column<any>[] = [
            { key: 'no', label: '#', align: 'right', render: (r) => <span className="mono">{r.no}</span> },
            { key: 'question', label: 'Question' },
            { key: 'answer', label: 'Answer', render: (r) => <span className="mono">{answerText(r.answer)}</span> },
          ]
          return (
            <Panel>
              <div className="table-wrap">
                <DataTable columns={cols} rows={rows} />
              </div>
              <details className="expander">
                <summary>Show the SQL behind each answer</summary>
                {rows.map((r) => (
                  <div key={r.no}>
                    <p className="panel-title">
                      Q{r.no}. {r.question}
                    </p>
                    <pre className="sql">{r.sql}</pre>
                  </div>
                ))}
              </details>
            </Panel>
          )
        }}
      </Guard>
    </>
  )
}

/* ================================================================== BONUS */
export function BonusPanel() {
  const daytime = useAsync(() => api.daytime(), [])
  const forecast = useAsync(() => api.forecast(), [])
  return (
    <>
      <SectionTitle
        n="★"
        title="Extra analysis"
        note="Do night buyers behave differently in the day, and where is night demand heading?"
        accent={C.pink}
      />
      <Panel>
        <p className="panel-title">Do night buyers also order more during the day?</p>
        <p className="panel-note">Nearly identical — night buyers are not unusually heavy daytime users.</p>
        <Guard state={daytime}>
          {(rows) => {
            const cols: Column<any>[] = [
              { key: 'label', label: 'Customer type', render: (r) => r.label.replace(/_/g, ' ') },
              { key: 'day_users', label: 'Daytime customers', align: 'right', render: (r) => <span className="mono">{num(r.day_users)}</span> },
              { key: 'day_orders', label: 'Daytime orders', align: 'right', render: (r) => <span className="mono">{num(r.day_orders)}</span> },
              { key: 'day_gmv', label: 'Daytime sales', align: 'right', render: (r) => <span className="mono">{inr(r.day_gmv)}</span> },
              { key: 'day_orders_per_user', label: 'Orders / customer', align: 'right', render: (r) => <span className="mono">{r.day_orders_per_user.toFixed(2)}</span> },
            ]
            return <DataTable columns={cols} rows={rows} />
          }}
        </Guard>
      </Panel>

      <SectionTitle
        n="↗"
        title="Where night demand is heading — next 4 weeks"
        accent={C.indigo}
      />
      <Panel>
        <Guard state={forecast}>
          {(rows) => (
            <div className="chart-wrap tall">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rows}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis
                    dataKey="ist_date"
                    stroke={C.axis}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v: string) => v.slice(5)}
                    minTickGap={24}
                  />
                  <YAxis stroke={C.axis} tickLine={false} axisLine={false} domain={['auto', 'auto']} />
                  <Tooltip {...tip} />
                  <Line
                    type="monotone"
                    dataKey="forecast_night_orders"
                    name="Night orders"
                    stroke={C.indigo}
                    strokeWidth={2.5}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Guard>
      </Panel>
    </>
  )
}

/* ==================================================================== ASK */
export function AskPanel() {
  const [q, setQ] = useState('')
  const [sent, setSent] = useState('')
  const res = useAsync(() => (sent ? api.ask(sent) : Promise.resolve({ columns: [], rows: [], hint: true })), [sent])

  return (
    <>
      <SectionTitle
        n="?"
        title="Ask the data"
        note="Type a plain-English question and get the answer straight from the data."
        accent={C.teal}
      />
      <Panel>
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault()
            setSent(q.trim())
          }}
        >
          <input
            className="q-input"
            value={q}
            placeholder="e.g. refund rate  ·  average order by city  ·  night share"
            onChange={(e) => setQ(e.target.value)}
          />
          <button
            type="submit"
            style={{
              flex: '0 0 120px',
              background: 'var(--indigo)',
              border: 0,
              color: '#fff',
              borderRadius: 10,
              fontWeight: 700,
              cursor: 'pointer',
              fontFamily: 'inherit',
            }}
          >
            Ask
          </button>
        </form>
        <div style={{ marginTop: 18 }}>
          {!sent && (
            <div className="loading" style={{ padding: '6px 0' }}>
              Try: “refund rate”, “average order by city”, or “night share”.
            </div>
          )}
          {sent && <Guard state={res}>{(data) => <AskResultView data={data} />}</Guard>}
        </div>
      </Panel>
    </>
  )
}

function AskResultView({ data }: { data: { columns: string[]; rows: Record<string, unknown>[]; hint: boolean } }) {
  if (data.hint || data.rows.length === 0) {
    return <div className="loading" style={{ padding: '6px 0' }}>No canned answer for that. Try: “refund rate”, “average order by city”, or “night share”.</div>
  }
  const cols: Column<any>[] = data.columns.map((c) => ({
    key: c as any,
    label: c.replace(/_/g, ' '),
    align: 'right' as const,
    render: (r: any) => <span className="mono">{typeof r[c] === 'number' ? r[c].toLocaleString('en-IN') : String(r[c])}</span>,
  }))
  return (
    <div className="table-wrap">
      <DataTable columns={cols} rows={data.rows} />
    </div>
  )
}
