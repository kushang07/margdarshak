import { useEffect, useState } from 'react'
import { api, inr } from '../api/client'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
  Legend, ReferenceLine, LineChart, Line
} from 'recharts'

export default function CashFlow() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/cashflow').then(r => setData(r.data)).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="text-center text-gray-400 py-20">Loading…</div>
  if (!data) return null

  // Running balance for sparkline
  const runningBalance = data.monthly_trend.reduce((acc, m, i) => {
    const prev = i === 0 ? data.current_balance : acc[i - 1].balance
    acc.push({ month: m.month, balance: prev + m.net })
    return acc
  }, [])

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Inflow', value: inr(data.total_inflow), color: 'text-green-600' },
          { label: 'Total Outflow', value: inr(data.total_outflow), color: 'text-red-500' },
          { label: 'Net Cash Flow', value: inr(data.net_cash_flow), color: data.net_cash_flow >= 0 ? 'text-green-600' : 'text-red-600' },
          { label: 'Current Balance', value: inr(data.current_balance), color: 'text-blue-600' },
        ].map(c => (
          <div key={c.label} className="card text-center">
            <div className="text-xs text-gray-500 mb-1">{c.label}</div>
            <div className={`text-xl font-bold ${c.color}`}>{c.value}</div>
          </div>
        ))}
      </div>

      {/* Inflow vs Outflow bars */}
      {data.monthly_trend?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Monthly Inflow vs Outflow</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data.monthly_trend} barGap={4}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}K`} />
              <Tooltip formatter={(v, n) => [inr(v), n]} />
              <Legend />
              <Bar dataKey="inflow" name="Inflow" fill="#10b981" radius={[3, 3, 0, 0]} />
              <Bar dataKey="outflow" name="Outflow" fill="#ef4444" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Net cash flow + reference line */}
      {data.monthly_trend?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Monthly Net Cash Flow</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={data.monthly_trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}K`} />
              <Tooltip formatter={(v) => [inr(v), 'Net']} />
              <ReferenceLine y={0} stroke="#6b7280" strokeDasharray="4 4" />
              <Bar dataKey="net" name="Net Cash Flow" radius={[3, 3, 0, 0]}>
                {data.monthly_trend.map((entry, i) => (
                  <rect key={i} fill={entry.net >= 0 ? '#10b981' : '#ef4444'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Monthly table */}
      <div className="card overflow-x-auto">
        <h2 className="section-title">Monthly Detail</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-500 border-b border-gray-100">
              <th className="text-left pb-2 font-medium">Month</th>
              <th className="text-right pb-2 font-medium">Inflow</th>
              <th className="text-right pb-2 font-medium">Outflow</th>
              <th className="text-right pb-2 font-medium">Net</th>
            </tr>
          </thead>
          <tbody>
            {data.monthly_trend.map(m => (
              <tr key={m.month} className="border-b border-gray-50 hover:bg-gray-50">
                <td className="py-2 text-gray-700">{m.month}</td>
                <td className="py-2 text-right text-green-600 font-medium">{inr(m.inflow)}</td>
                <td className="py-2 text-right text-red-500 font-medium">{inr(m.outflow)}</td>
                <td className={`py-2 text-right font-semibold ${m.net >= 0 ? 'text-green-600' : 'text-red-600'}`}>{inr(m.net)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
