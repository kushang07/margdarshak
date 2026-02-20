import { useEffect, useState } from 'react'
import { TrendingUp, TrendingDown, Wallet, Package, Users, Building2, AlertTriangle } from 'lucide-react'
import { api, inr } from '../api/client'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid
} from 'recharts'

function KPICard({ label, value, sub, icon: Icon, color, trend }) {
  const colorMap = {
    blue: 'bg-blue-50 text-blue-600',
    green: 'bg-green-50 text-green-600',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    purple: 'bg-purple-50 text-purple-600',
    indigo: 'bg-indigo-50 text-indigo-600',
  }
  return (
    <div className="card flex items-start gap-4">
      <div className={`p-2.5 rounded-lg ${colorMap[color]}`}>
        <Icon size={20} />
      </div>
      <div className="flex-1 min-w-0">
        <div className="text-xs text-gray-500 mb-0.5">{label}</div>
        <div className="text-xl font-bold text-gray-900 truncate">{value}</div>
        {sub && <div className="text-xs text-gray-500 mt-0.5">{sub}</div>}
      </div>
      {trend !== undefined && (
        <div className={`flex items-center gap-1 text-xs font-medium ${trend >= 0 ? 'text-green-600' : 'text-red-500'}`}>
          {trend >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
          {Math.abs(trend)}%
        </div>
      )}
    </div>
  )
}

export default function Dashboard() {
  const [kpis, setKpis] = useState(null)
  const [cashflow, setCashflow] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.get('/kpis'), api.get('/cashflow')]).then(([k, c]) => {
      setKpis(k.data)
      setCashflow(c.data)
    }).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="text-center text-gray-400 py-20">Loading…</div>
  if (!kpis) return <div className="text-center text-gray-400 py-20">No data available</div>

  return (
    <div className="space-y-6">
      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard label="Total Revenue" value={inr(kpis.revenue)} color="blue" icon={TrendingUp}
          sub={`Net: ${inr(kpis.net_profit)} (${kpis.net_margin_pct}%)`} />
        <KPICard label="Cash Balance" value={inr(kpis.cash_balance)} color="green" icon={Wallet}
          sub={`Net flow: ${inr(kpis.net_cash_flow)}`} />
        <KPICard label="Receivables" value={inr(kpis.receivables)} color="amber" icon={Users}
          sub="Outstanding from customers" />
        <KPICard label="Payables" value={inr(kpis.payables)} color="red" icon={Building2}
          sub="Due to vendors" />
        <KPICard label="Stock Value" value={inr(kpis.stock_value)} color="purple" icon={Package}
          sub={`${kpis.slow_moving_items} slow-moving items`} />
        <KPICard label="Net Profit" value={inr(kpis.net_profit)} color="indigo" icon={TrendingUp}
          sub={`Margin: ${kpis.net_margin_pct}%`} />
        <KPICard label="Working Capital" value={inr(kpis.receivables - kpis.payables)} color={kpis.receivables > kpis.payables ? 'green' : 'red'}
          icon={Wallet} sub="Receivables − Payables" />
        <KPICard label="Cash + Bank" value={inr(kpis.cash_balance)} color="blue" icon={Wallet}
          sub="Current liquid position" />
      </div>

      {/* Cash Flow Chart */}
      {cashflow?.monthly_trend?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Cash Flow — Monthly Trend</h2>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={cashflow.monthly_trend} margin={{ top: 5, right: 20, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="inflow" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="outflow" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ef4444" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}K`} />
              <Tooltip formatter={(v, n) => [inr(v), n === 'inflow' ? 'Inflow' : 'Outflow']} />
              <Area type="monotone" dataKey="inflow" stroke="#3b82f6" fill="url(#inflow)" strokeWidth={2} name="inflow" />
              <Area type="monotone" dataKey="outflow" stroke="#ef4444" fill="url(#outflow)" strokeWidth={2} name="outflow" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Alerts */}
      {kpis.slow_moving_items > 0 && (
        <div className="flex items-start gap-3 bg-amber-50 border border-amber-200 rounded-xl p-4">
          <AlertTriangle size={16} className="text-amber-500 mt-0.5 flex-shrink-0" />
          <div className="text-sm text-amber-800">
            <span className="font-semibold">{kpis.slow_moving_items} slow-moving stock items</span> detected (no sale in 30+ days).
            Visit the <span className="underline cursor-pointer">Inventory</span> tab for details.
          </div>
        </div>
      )}
      {kpis.receivables > kpis.cash_balance * 2 && (
        <div className="flex items-start gap-3 bg-red-50 border border-red-200 rounded-xl p-4">
          <AlertTriangle size={16} className="text-red-500 mt-0.5 flex-shrink-0" />
          <div className="text-sm text-red-800">
            <span className="font-semibold">High receivables</span> ({inr(kpis.receivables)}) vs cash ({inr(kpis.cash_balance)}).
            Follow up on collections to improve liquidity.
          </div>
        </div>
      )}
    </div>
  )
}
