import { useEffect, useState } from 'react'
import { api, inr } from '../api/client'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell } from 'recharts'

const TAB_COLORS = {
  customers: '#3b82f6',
  vendors: '#10b981',
}

export default function CustomerVendor() {
  const [tab, setTab] = useState('customers')
  const [customers, setCustomers] = useState(null)
  const [vendors, setVendors] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.get('/customers'), api.get('/vendors')]).then(([c, v]) => {
      setCustomers(c.data)
      setVendors(v.data)
    }).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="text-center text-gray-400 py-20">Loading…</div>

  const data = tab === 'customers' ? customers : vendors
  const list = tab === 'customers' ? customers?.customers : vendors?.vendors
  const color = TAB_COLORS[tab]

  return (
    <div className="space-y-6">
      {/* Tabs */}
      <div className="flex gap-2">
        {['customers', 'vendors'].map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm rounded-lg font-medium transition-colors capitalize
              ${tab === t ? 'bg-blue-600 text-white' : 'bg-white text-gray-600 border border-gray-200 hover:bg-gray-50'}`}>
            {t}
          </button>
        ))}
      </div>

      {/* Summary Cards */}
      {data && (
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
          <div className="card text-center">
            <div className="text-xs text-gray-500 mb-1">Total {tab === 'customers' ? 'Customers' : 'Vendors'}</div>
            <div className="text-2xl font-bold text-gray-900">{data.total_customers ?? data.total_vendors}</div>
          </div>
          <div className="card text-center">
            <div className="text-xs text-gray-500 mb-1">{tab === 'customers' ? 'Total Sales' : 'Total Purchases'}</div>
            <div className="text-2xl font-bold" style={{ color }}>{inr(data.total_sales ?? data.total_purchases)}</div>
          </div>
          <div className="card text-center">
            <div className="text-xs text-gray-500 mb-1">Total Outstanding</div>
            <div className={`text-2xl font-bold ${data.total_outstanding > 0 ? 'text-amber-600' : 'text-green-600'}`}>
              {inr(data.total_outstanding)}
            </div>
          </div>
        </div>
      )}

      {/* Bar Chart — Top 8 */}
      {list?.length > 0 && (
        <div className="card">
          <h2 className="section-title">Top {tab === 'customers' ? 'Customers' : 'Vendors'} by {tab === 'customers' ? 'Sales' : 'Purchases'}</h2>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={list.slice(0, 8)} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" horizontal={false} />
              <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={v => inr(v)} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 11 }} width={130} />
              <Tooltip formatter={v => inr(v)} />
              <Bar dataKey={tab === 'customers' ? 'total_sales' : 'total_purchases'}
                name={tab === 'customers' ? 'Sales' : 'Purchases'} fill={color} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      {list && (
        <div className="card overflow-x-auto">
          <h2 className="section-title">
            {tab === 'customers' ? 'Customer' : 'Vendor'} Detail
          </h2>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 border-b border-gray-100">
                <th className="text-left pb-2 font-medium">Name</th>
                <th className="text-right pb-2 font-medium">{tab === 'customers' ? 'Total Sales' : 'Total Purchases'}</th>
                {tab === 'customers' && <th className="text-right pb-2 font-medium">Received</th>}
                {tab === 'vendors' && <th className="text-right pb-2 font-medium">Paid</th>}
                <th className="text-right pb-2 font-medium">Outstanding</th>
                {tab === 'customers' && <th className="text-right pb-2 font-medium">Collection %</th>}
              </tr>
            </thead>
            <tbody>
              {list.map(row => (
                <tr key={row.name} className="border-b border-gray-50 hover:bg-gray-50">
                  <td className="py-2 font-medium text-gray-800">{row.name}</td>
                  <td className="py-2 text-right text-gray-900 font-medium">
                    {inr(row.total_sales ?? row.total_purchases)}
                  </td>
                  {tab === 'customers' && (
                    <td className="py-2 text-right text-green-600">{inr(row.total_received)}</td>
                  )}
                  {tab === 'vendors' && (
                    <td className="py-2 text-right text-green-600">{inr(row.total_paid)}</td>
                  )}
                  <td className={`py-2 text-right font-semibold ${row.outstanding > 0 ? 'text-amber-600' : 'text-green-600'}`}>
                    {inr(row.outstanding)}
                  </td>
                  {tab === 'customers' && (
                    <td className="py-2 text-right">
                      <span className={`text-xs font-medium px-2 py-0.5 rounded-full
                        ${row.collection_rate_pct >= 80 ? 'bg-green-50 text-green-700' :
                          row.collection_rate_pct >= 50 ? 'bg-amber-50 text-amber-700' : 'bg-red-50 text-red-700'}`}>
                        {row.collection_rate_pct}%
                      </span>
                    </td>
                  )}
                </tr>
              ))}
              {list.length === 0 && (
                <tr><td colSpan={5} className="py-6 text-center text-gray-400">No data</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
