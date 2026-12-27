import { useEffect, useMemo, useState } from 'react'
import { api, type Filters } from './api'
import { C, ErrorBox, Loading, inr, useAsync } from './components'
import {
  AskPanel,
  BonusPanel,
  ExperimentPanel,
  OverviewPanel,
  QualityPanel,
  QuestionsPanel,
} from './panels'

type ViewId = 'overview' | 'experiment' | 'quality' | 'questions' | 'bonus' | 'ask'

const NAV: { id: ViewId; icon: string; label: string }[] = [
  { id: 'overview', icon: '01', label: 'Overview' },
  { id: 'experiment', icon: '02', label: 'Free-delivery test' },
  { id: 'quality', icon: '03', label: 'Data cleaning' },
  { id: 'questions', icon: '04', label: 'The 12 questions' },
  { id: 'bonus', icon: '05', label: 'Extra analysis' },
  { id: 'ask', icon: '06', label: 'Ask the data' },
]

const toggle = (arr: string[], v: string) =>
  arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]

export default function App() {
  const [view, setView] = useState<ViewId>('overview')
  const [theme, setTheme] = useState<'light' | 'dark'>(() =>
    (localStorage.getItem('zippto-theme') as 'light' | 'dark') || 'light',
  )
  const meta = useAsync(() => api.meta(), [])
  const [filters, setFilters] = useState<Filters | null>(null)

  const heroFilterKey = filters ? JSON.stringify(filters) : ''
  const nightDay = useAsync(
    () => api.nightDay(filters ?? undefined),
    [heroFilterKey],
  )
  const expRes = useAsync(() => api.expResults(), [])

  useEffect(() => {
    if (meta.data && !filters) {
      setFilters({
        cities: meta.data.cities,
        band: 'all',
        groups: meta.data.groups,
        weekMin: meta.data.week_min,
        weekMax: meta.data.week_max,
      })
    }
  }, [meta.data, filters])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('zippto-theme', theme)
  }, [theme])

  const hero = useMemo(() => {
    const night = nightDay.data?.find((r) => r.band === 'night')
    const day = nightDay.data?.find((r) => r.band === 'day')
    const lift = expRes.data?.find((r) => r.metric === 'freq_per_user')
    return {
      night: night?.cm_per_order ?? -21.52,
      day: day?.cm_per_order ?? 97.17,
      lift: lift?.lift_pct ?? 14.85,
    }
  }, [nightDay.data, expRes.data])

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="mark" aria-hidden="true">Z</div>
          <div>
            <div className="name">Zippto Night Owl</div>
            <div className="sub">Late-night order analytics</div>
          </div>
        </div>

        <button
          className="theme-toggle"
          type="button"
          aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
          onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
        >
          <span>{theme === 'light' ? 'Light' : 'Dark'}</span>
          <span className="theme-switch" aria-hidden="true">
            <span />
          </span>
        </button>

        <nav className="nav">
          {NAV.map((n) => (
            <button key={n.id} className={view === n.id ? 'active' : ''} onClick={() => setView(n.id)}>
              <span className="ico">{n.icon}</span>
              {n.label}
            </button>
          ))}
        </nav>

        <div className="filter-head">Filters</div>
        {!filters ? (
          <div className="foot">Loading filters…</div>
        ) : (
          <>
            <div className="fgroup">
              <div className="flabel">City</div>
              <button
                className={'pill' + (filters.cities.length === (meta.data?.cities.length ?? 0) ? ' on' : '')}
                onClick={() => setFilters({ ...filters, cities: meta.data?.cities ?? [] })}
              >
                All
              </button>
              {(meta.data?.cities ?? []).map((c) => (
                <button
                  key={c}
                  className={'pill' + (filters.cities.includes(c) ? ' on' : '')}
                  onClick={() => setFilters({ ...filters, cities: toggle(filters.cities, c) })}
                >
                  {c}
                </button>
              ))}
            </div>

            <div className="fgroup">
              <div className="flabel">Time of day</div>
              <div className="seg">
                {(
                  [
                    ['all', 'All'],
                    ['night', 'Night'],
                    ['day', 'Day'],
                  ] as const
                ).map(([v, l]) => (
                  <button
                    key={v}
                    className={filters.band === v ? 'on' : ''}
                    onClick={() => setFilters({ ...filters, band: v })}
                  >
                    {l}
                  </button>
                ))}
              </div>
            </div>

            <div className="fgroup">
              <div className="flabel">Customer group</div>
              {['free_delivery', 'control'].map((g) => (
                <button
                  key={g}
                  className={'pill' + (filters.groups.includes(g) ? ' on' : '')}
                  onClick={() => setFilters({ ...filters, groups: toggle(filters.groups, g) })}
                >
                  {g === 'free_delivery' ? 'Free delivery' : 'Control'}
                </button>
              ))}
            </div>

            <div className="fgroup">
              <div className="flabel">Weeks (1 = launch week)</div>
              <div className="weekrow">
                <input
                  type="number"
                  min={meta.data?.week_min}
                  max={filters.weekMax}
                  value={filters.weekMin}
                  onChange={(e) => {
                    const value = Number(e.target.value)
                    if (Number.isNaN(value)) return
                    setFilters({
                      ...filters,
                      weekMin: Math.min(Math.max(value, meta.data?.week_min ?? 1), filters.weekMax),
                    })
                  }}
                />
                <span style={{ color: 'var(--muted-2)' }}>–</span>
                <input
                  type="number"
                  min={filters.weekMin}
                  max={meta.data?.week_max}
                  value={filters.weekMax}
                  onChange={(e) => {
                    const value = Number(e.target.value)
                    if (Number.isNaN(value)) return
                    setFilters({
                      ...filters,
                      weekMax: Math.max(Math.min(value, meta.data?.week_max ?? 16), filters.weekMin),
                    })
                  }}
                />
              </div>
            </div>

            <div className="foot">
              Every number on the Overview page updates with these filters.
            </div>
          </>
        )}
      </aside>

      <main className="main">
        <header className="hero">
          <h1>Zippto Night Owl</h1>
          <p>Did our midnight-to-4am delivery launch make money? Here is the answer, in plain numbers.</p>
          <div className="chips">
            <span className="chip">Night = 00:00–03:59 IST</span>
            <span className="chip">Since launch ≥ 28 Sep 2026</span>
            <span className="chip">Cleaned, delivered orders only</span>
          </div>
        </header>

        <div style={{ marginTop: 22 }}>
          <div className="answer-line">
            <b>Late-night delivery is currently losing money.</b> After all costs, a night order loses roughly{' '}
            <b>₹{Math.abs(hero.night).toFixed(0)}</b>, while a daytime order earns about{' '}
            <b>₹{hero.day.toFixed(0)}</b>. But the free-delivery trial <b>did</b> grow night orders by{' '}
            <b>+{hero.lift.toFixed(0)}% per customer</b> — so demand can be built; it just does not cover its
            cost yet.
          </div>
          <div className="grid">
            <div className="stat" style={{ ['--accent' as string]: C.red }}>
              <div className="stat-lab">A night order makes</div>
              <div className="stat-val" style={{ color: C.red }}>
                {inr(hero.night)}
              </div>
              <div className="stat-sub">loses money</div>
            </div>
            <div className="stat" style={{ ['--accent' as string]: C.green }}>
              <div className="stat-lab">A day order makes</div>
              <div className="stat-val" style={{ color: C.green }}>
                {inr(hero.day)}
              </div>
              <div className="stat-sub">healthy</div>
            </div>
            <div className="stat" style={{ ['--accent' as string]: C.indigo }}>
              <div className="stat-lab">Free delivery grew night orders</div>
              <div className="stat-val">+{hero.lift.toFixed(1)}%</div>
              <div className="stat-sub">per customer</div>
            </div>
          </div>
        </div>

        <details className="expander" style={{ marginTop: 22 }}>
          <summary>New here? Read this first</summary>
          <div className="panel" style={{ marginTop: 8 }}>
            <p className="panel-note">
              We launched midnight-to-4am (00:00–03:59 IST) delivery in 4 cities and ran a free-delivery test.
              This dashboard checks one thing: <i>does the night business make money?</i>
            </p>
            <table className="glosa">
              <tbody>
                <tr>
                  <td>GMV / Sales</td>
                  <td>Total value of orders before any costs are taken out</td>
                </tr>
                <tr>
                  <td>Profit per order</td>
                  <td>What is left after rider pay + packaging + overnight store costs</td>
                </tr>
                <tr>
                  <td>Night</td>
                  <td>Orders placed between 00:00 and 03:59 IST</td>
                </tr>
                <tr>
                  <td>Since launch</td>
                  <td>Orders placed on or after 28 Sep 2026</td>
                </tr>
                <tr>
                  <td>Control group</td>
                  <td>Customers who did <i>not</i> get free delivery (the comparison baseline)</td>
                </tr>
              </tbody>
            </table>
          </div>
        </details>

        <div style={{ marginTop: 26 }}>
          {meta.error && <ErrorBox message={meta.error} />}
          {view === 'overview' && filters && <OverviewPanel filters={filters} />}
          {view === 'experiment' && <ExperimentPanel />}
          {view === 'quality' && (meta.loading ? <Loading /> : <QualityPanel meta={meta.data} />)}
          {view === 'questions' && <QuestionsPanel />}
          {view === 'bonus' && <BonusPanel />}
          {view === 'ask' && <AskPanel />}
        </div>
      </main>
    </div>
  )
}
