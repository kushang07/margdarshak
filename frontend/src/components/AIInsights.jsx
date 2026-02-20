import { useEffect, useState } from 'react'
import { Sparkles, AlertTriangle, TrendingUp, CheckCircle, Send, Loader } from 'lucide-react'
import { api } from '../api/client'

const SEVERITY_COLOR = {
  high: 'bg-red-50 border-red-200 text-red-800',
  medium: 'bg-amber-50 border-amber-200 text-amber-800',
  low: 'bg-blue-50 border-blue-200 text-blue-800',
}

const PRIORITY_COLOR = ['', 'bg-red-100 text-red-700', 'bg-amber-100 text-amber-700', 'bg-blue-100 text-blue-700']

function ScoreRing({ score, label }) {
  const color = score >= 75 ? '#10b981' : score >= 50 ? '#f59e0b' : '#ef4444'
  const r = 40
  const circ = 2 * Math.PI * r
  const dash = (score / 100) * circ
  return (
    <div className="flex flex-col items-center gap-1">
      <svg width="100" height="100" viewBox="0 0 100 100">
        <circle cx="50" cy="50" r={r} fill="none" stroke="#e5e7eb" strokeWidth="10" />
        <circle cx="50" cy="50" r={r} fill="none" stroke={color} strokeWidth="10"
          strokeDasharray={`${dash} ${circ}`} strokeLinecap="round"
          transform="rotate(-90 50 50)" />
        <text x="50" y="55" textAnchor="middle" fontSize="22" fontWeight="700" fill={color}>{score}</text>
      </svg>
      <span className="text-sm font-semibold" style={{ color }}>{label}</span>
    </div>
  )
}

export default function AIInsights() {
  const [insights, setInsights] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState(null)
  const [asking, setAsking] = useState(false)

  const fetchInsights = () => {
    setLoading(true)
    setError(null)
    api.get('/insights').then(r => setInsights(r.data)).catch(e => {
      setError(e.response?.data?.detail || 'Failed to get insights.')
    }).finally(() => setLoading(false))
  }

  useEffect(() => { fetchInsights() }, [])

  const handleAsk = async () => {
    if (!question.trim()) return
    setAsking(true)
    setAnswer(null)
    try {
      const r = await api.post('/ask', { question })
      setAnswer(r.data.answer)
    } catch (e) {
      setAnswer('Error: ' + (e.response?.data?.detail || 'Could not get answer.'))
    } finally {
      setAsking(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles size={18} className="text-blue-500" />
          <span className="text-sm text-gray-600">Powered by Claude AI — analyzing your Tally data</span>
        </div>
        <button onClick={fetchInsights} disabled={loading}
          className="px-4 py-2 text-sm bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg font-medium transition-colors">
          {loading ? 'Analyzing…' : 'Refresh Insights'}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-700">{error}</div>
      )}

      {loading && (
        <div className="card flex flex-col items-center gap-3 py-16">
          <Loader size={28} className="text-blue-500 animate-spin" />
          <div className="text-gray-600 text-sm">Claude is analyzing your business data…</div>
        </div>
      )}

      {insights && !loading && (
        <>
          {/* Score + Summary */}
          <div className="card flex flex-col lg:flex-row items-center gap-6">
            <ScoreRing score={insights.health_score} label={insights.health_label} />
            <div className="flex-1">
              <h2 className="text-lg font-semibold text-gray-800 mb-2">Business Health Summary</h2>
              <p className="text-gray-600 leading-relaxed">{insights.executive_summary}</p>
            </div>
          </div>

          {/* Key Risks */}
          {insights.key_risks?.length > 0 && (
            <div className="card">
              <h2 className="section-title flex items-center gap-2">
                <AlertTriangle size={16} className="text-red-500" /> Key Risks
              </h2>
              <div className="space-y-3">
                {insights.key_risks.map((r, i) => (
                  <div key={i} className={`border rounded-lg p-3 ${SEVERITY_COLOR[r.severity] || SEVERITY_COLOR.medium}`}>
                    <div className="flex items-center gap-2 mb-1">
                      <span className="font-semibold text-sm">{r.title}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full font-medium capitalize
                        ${r.severity === 'high' ? 'bg-red-200 text-red-800' :
                          r.severity === 'medium' ? 'bg-amber-200 text-amber-800' : 'bg-blue-200 text-blue-800'}`}>
                        {r.severity}
                      </span>
                    </div>
                    <p className="text-sm opacity-90">{r.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Opportunities + Actions */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {insights.opportunities?.length > 0 && (
              <div className="card">
                <h2 className="section-title flex items-center gap-2">
                  <TrendingUp size={16} className="text-green-500" /> Opportunities
                </h2>
                <div className="space-y-3">
                  {insights.opportunities.map((o, i) => (
                    <div key={i} className="bg-green-50 border border-green-200 rounded-lg p-3">
                      <div className="font-semibold text-sm text-green-800 mb-1">{o.title}</div>
                      <p className="text-sm text-green-700">{o.detail}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {insights.action_items?.length > 0 && (
              <div className="card">
                <h2 className="section-title flex items-center gap-2">
                  <CheckCircle size={16} className="text-blue-500" /> Action Items
                </h2>
                <div className="space-y-3">
                  {insights.action_items.map((a, i) => (
                    <div key={i} className="flex gap-3">
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0 mt-0.5
                        ${PRIORITY_COLOR[parseInt(a.priority)] || PRIORITY_COLOR[3]}`}>
                        {a.priority}
                      </div>
                      <div>
                        <div className="text-sm font-medium text-gray-800">{a.action}</div>
                        <div className="text-xs text-gray-500 mt-0.5">{a.impact}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Additional insights */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {[
              { label: 'Cash Outlook', text: insights.cash_outlook, color: 'blue' },
              { label: 'Receivables', text: insights.receivables_insight, color: 'amber' },
              { label: 'Inventory', text: insights.inventory_insight, color: 'purple' },
            ].map(c => (
              <div key={c.label} className="card">
                <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">{c.label}</div>
                <p className="text-sm text-gray-700 leading-relaxed">{c.text}</p>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Ask a question */}
      <div className="card">
        <h2 className="section-title flex items-center gap-2">
          <Sparkles size={16} className="text-blue-500" /> Ask Claude About Your Business
        </h2>
        <div className="flex gap-3">
          <input
            type="text"
            value={question}
            onChange={e => setQuestion(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleAsk()}
            placeholder="e.g. Which customers have the worst collection rate? How can I improve cash flow?"
            className="flex-1 px-4 py-2.5 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
          <button onClick={handleAsk} disabled={asking || !question.trim()}
            className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg transition-colors flex items-center gap-2">
            {asking ? <Loader size={14} className="animate-spin" /> : <Send size={14} />}
            Ask
          </button>
        </div>
        {answer && (
          <div className="mt-4 bg-blue-50 border border-blue-200 rounded-lg p-4 text-sm text-blue-900 leading-relaxed">
            {answer}
          </div>
        )}
      </div>
    </div>
  )
}
