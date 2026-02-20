import { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle } from 'lucide-react'
import { api, inr } from '../api/client'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell } from 'recharts'

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899']

export default function Inventory() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')

  useEffect(() => {
    api.get('/inventory').then(r => setData(r.data)).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="text-center text-gray-400 py-20">Loading…</div>
  if (!data) return null

  const filtered = data.items.filter(i => filter === 'slow' ? i.is_slow_moving : true)

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
        <div className="card text-center">
          <div className="text-xs text-gray-500 mb-1">Total Items</div>
          <div className="text-2xl font-bold text-gray-900">{data.total_items}</div>
        </div>
        <div className="card text-center">
          <div className="text-xs text-gray-500 mb-1">Total Stock Value</div>
          <div className="text-2xl font-bold text-blue-600">{inr(data.total_stock_value)}</div>
        </div>
        <div className="card text-center">
          <div className="text-xs text-gray-500 mb-1">Slow-Moving Items</div>
          <div className={`text-2xl font-bold ${data.slow_moving_count > 0 ? 'text-amber-600' : 'text-green-600'}`}>
            {data.slow_moving_count}
          </div>
        </div>
      </div>

      {/* By group chart */}
      {data.by_group?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Stock Value by Category</h2>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={data.by_group} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" horizontal={false} />
              <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={v => inr(v)} />
              <YAxis type="category" dataKey="group" tick={{ fontSize: 11 }} width={100} />
              <Tooltip formatter={v => inr(v)} />
              <Bar dataKey="value" name="Value" radius={[0, 4, 4, 0]}>
                {data.by_group.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Items table */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="section-title mb-0">Stock Items</h2>
          <div className="flex gap-2">
            {['all', 'slow'].map(f => (
              <button key={f} onClick={() => setFilter(f)}
                className={`px-3 py-1 text-xs rounded-lg font-medium transition-colors
                  ${filter === f ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}>
                {f === 'all' ? 'All Items' : `Slow-Moving (${data.slow_moving_count})`}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 border-b border-gray-100">
                <th className="text-left pb-2 font-medium">Item</th>
                <th className="text-left pb-2 font-medium">Group</th>
                <th className="text-right pb-2 font-medium">Qty</th>
                <th className="text-right pb-2 font-medium">Value</th>
                <th className="text-right pb-2 font-medium">Days Since Sale</th>
                <th className="text-center pb-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(item => (
                <tr key={item.name} className="border-b border-gray-50 hover:bg-gray-50">
                  <td className="py-2 font-medium text-gray-800">{item.name}</td>
                  <td className="py-2 text-gray-500">{item.group}</td>
                  <td className="py-2 text-right text-gray-700">{item.quantity} {item.unit}</td>
                  <td className="py-2 text-right font-medium text-gray-900">{inr(item.value)}</td>
                  <td className="py-2 text-right text-gray-600">
                    {item.days_since_sale !== null ? `${item.days_since_sale}d` : '—'}
                  </td>
                  <td className="py-2 text-center">
                    {item.is_slow_moving
                      ? <span className="inline-flex items-center gap-1 text-xs bg-amber-50 text-amber-700 px-2 py-0.5 rounded-full">
                          <AlertTriangle size={10} /> Slow
                        </span>
                      : <span className="inline-flex items-center gap-1 text-xs bg-green-50 text-green-700 px-2 py-0.5 rounded-full">
                          <CheckCircle size={10} /> Active
                        </span>}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr><td colSpan={6} className="py-6 text-center text-gray-400">No items</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
