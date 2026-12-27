import { useEffect, useState, type ReactNode } from 'react'

export const C = {
  indigo: '#5B61A8',
  teal: '#167D70',
  green: '#277A52',
  red: '#B94B4B',
  orange: '#B56A32',
  pink: '#A85A84',
  blue: '#497AA7',
  grid: '#E5E8DF',
  axis: '#7A8375',
}

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | undefined>(undefined)
  const [error, setError] = useState<string | undefined>(undefined)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let alive = true
    setLoading(true)
    setError(undefined)
    fn()
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(String(e)))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return { data, error, loading }
}

const numFmt = (n: number) => Math.round(n).toLocaleString('en-IN')
export const num = numFmt
export const inr = (n: number) => '₹' + numFmt(n)
export const inr2 = (n: number) =>
  '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const pct = (n: number, d = 1) => (n >= 0 ? '' : '') + n.toFixed(d) + '%'
export const signed = (n: number, d = 1) => (n >= 0 ? '+' : '') + n.toFixed(d) + '%'

export function StatCard({
  label,
  value,
  sub,
  accent = C.indigo,
}: {
  label: string
  value: string
  sub?: string
  accent?: string
}) {
  return (
    <div className="stat" style={{ ['--accent' as string]: accent }}>
      <div className="stat-lab">{label}</div>
      <div className="stat-val">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  )
}

export function Panel({ children, pad = true }: { children: ReactNode; pad?: boolean }) {
  return <div className={pad ? 'panel' : 'panel panel-flush'}>{children}</div>
}

export function SectionTitle({
  n,
  title,
  note,
  accent = C.indigo,
}: {
  n: string
  title: string
  note?: string
  accent?: string
}) {
  return (
    <>
      <div className="sec" style={{ ['--accent' as string]: accent }}>
        <div className="sec-n">{n}</div>
        <h2>{title}</h2>
      </div>
      {note && <div className="sec-note">{note}</div>}
    </>
  )
}

export type Column<T> = {
  key: keyof T & string
  label: string
  align?: 'left' | 'right'
  render?: (row: T) => ReactNode
}

export function DataTable<T extends Record<string, unknown>>({
  columns,
  rows,
}: {
  columns: Column<T>[]
  rows: T[]
}) {
  return (
    <div className="table-wrap">
      <table className="tbl">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} style={{ textAlign: c.align ?? 'left' }}>
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c.key} style={{ textAlign: c.align ?? 'left' }}>
                  {c.render ? c.render(row) : String(row[c.key] ?? '')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="loading">
      <span className="spinner" />
      {label}
    </div>
  )
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="errorbox">
      <b>Could not load data.</b>
      <div>{message}</div>
      <div className="hint">Is the API running on port 8000?</div>
    </div>
  )
}
