import { useEffect, useState } from 'react'
import { api, inr } from '../api/client'
import {
  ResponsiveContainer, ComposedChart, Bar, Line, XAxis, YAxis, Tooltip,
  CartesianGrid, Legend, Cell, PieChart, Pie
} from 'recharts'

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16']

export default function PnL() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/pnl').then(r => setData(r.data)).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="text-center text-gray-400 py-20">Loading…</div>
  if (!data) return null

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Revenue', value: inr(data.total_revenue), color: 'text-blue-600' },
          { label: 'Gross Profit', value: `${inr(data.gross_profit)} (${data.gross_margin_pct}%)`, color: 'text-green-600' },
          { label: 'Net Profit', value: `${inr(data.net_profit)} (${data.net_margin_pct}%)`, color: data.net_profit >= 0 ? 'text-green-600' : 'text-red-600' },
          { label: 'Total Expenses', value: inr(data.total_expenses), color: 'text-red-500' },
        ].map(c => (
          <div key={c.label} className="card text-center">
            <div className="text-xs text-gray-500 mb-1">{c.label}</div>
            <div className={`text-xl font-bold ${c.color}`}>{c.value}</div>
          </div>
        ))}
      </div>

      {/* Monthly Revenue + Net Profit chart */}
      {data.monthly_trend?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Monthly Revenue & Net Profit</h2>
          <ResponsiveContainer width="100%" height={260}>
            <ComposedChart data={data.monthly_trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}K`} />
              <Tooltip formatter={(v, n) => [inr(v), n]} />
              <Legend />
              <Bar dataKey="revenue" name="Revenue" fill="#3b82f6" opacity={0.85} radius={[3, 3, 0, 0]} />
              <Bar dataKey="cogs" name="COGS" fill="#f59e0b" opacity={0.85} radius={[3, 3, 0, 0]} />
              <Bar dataKey="expenses" name="Expenses" fill="#ef4444" opacity={0.85} radius={[3, 3, 0, 0]} />
              <Line dataKey="net_profit" name="Net Profit" stroke="#10b981" strokeWidth={2.5} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Margin Trend */}
      {data.monthly_trend?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Margin % Trend</h2>
          <ResponsiveContainer width="100%" height={200}>
            <ComposedChart data={data.monthly_trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `${v}%`} />
              <Tooltip formatter={(v, n) => [`${v}%`, n]} />
              <Legend />
              <Line dataKey="gross_margin_pct" name="Gross Margin %" stroke="#10b981" strokeWidth={2} dot={false} />
              <Line dataKey="net_margin_pct" name="Net Margin %" stroke="#3b82f6" strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Expense Breakdown */}
      {data.expense_breakdown?.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card">
            <h2 className="section-title">Expense Breakdown</h2>
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={data.expense_breakdown} dataKey="amount" nameKey="name"
                  cx="50%" cy="50%" outerRadius={90} label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                  labelLine={false}>
                  {data.expense_breakdown.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip formatter={v => inr(v)} />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="card">
            <h2 className="section-title">Top Expenses</h2>
            <div className="space-y-2">
              {data.expense_breakdown.map((e, i) => {
                const pct = data.total_expenses > 0 ? (e.amount / data.total_expenses * 100).toFixed(1) : 0
                return (
                  <div key={e.name} className="flex items-center gap-3">
                    <div className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                    <div className="flex-1 min-w-0">
                      <div className="flex justify-between text-sm">
                        <span className="text-gray-700 truncate">{e.name}</span>
                        <span className="text-gray-900 font-medium ml-2">{inr(e.amount)}</span>
                      </div>
                      <div className="w-full bg-gray-100 rounded-full h-1 mt-1">
                        <div className="h-1 rounded-full" style={{ width: `${pct}%`, background: COLORS[i % COLORS.length] }} />
                      </div>
                    </div>
                    <span className="text-xs text-gray-400 w-10 text-right">{pct}%</span>
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
