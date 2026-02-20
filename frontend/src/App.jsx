import { useState, useEffect, useRef, useCallback } from 'react'
import { api } from './api/client'
import { Send, RefreshCw, Database, Wifi, WifiOff, ChevronDown } from 'lucide-react'

// ── Minimal markdown renderer ─────────────────────────────────────────────────
function Markdown({ text }) {
  const lines = text.split('\n')
  const nodes = []
  let listBuf = []

  const flushList = () => {
    if (listBuf.length) {
      nodes.push(<ul key={nodes.length} className="list-disc pl-5 my-1 space-y-0.5">{listBuf}</ul>)
      listBuf = []
    }
  }

  lines.forEach((line, i) => {
    const trimmed = line.trim()
    if (!trimmed) { flushList(); return }

    const isBullet = /^[-•*] /.test(trimmed) || /^\d+\. /.test(trimmed)
    const content = trimmed
      .replace(/^[-•*] /, '').replace(/^\d+\. /, '')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')
      .replace(/`(.+?)`/g, '<code class="bg-white/10 text-emerald-300 text-xs px-1 rounded">$1</code>')

    if (isBullet) {
      listBuf.push(<li key={i} dangerouslySetInnerHTML={{ __html: content }} />)
    } else {
      flushList()
      const isHeading = /^#{1,3} /.test(line)
      const headingText = line.replace(/^#+\s/, '')
      nodes.push(isHeading
        ? <p key={i} className="font-semibold mt-2 mb-0.5" dangerouslySetInnerHTML={{ __html: headingText }} />
        : <p key={i} className="leading-relaxed" dangerouslySetInnerHTML={{ __html: content }} />
      )
    }
  })
  flushList()

  return <div className="space-y-1 text-sm">{nodes}</div>
}

// ── Typing dots ───────────────────────────────────────────────────────────────
function TypingDots() {
  return (
    <div className="flex items-center gap-1 px-4 py-3">
      {[0, 1, 2].map(i => (
        <span key={i} className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-bounce"
          style={{ animationDelay: `${i * 0.15}s` }} />
      ))}
    </div>
  )
}

// ── Suggestion chip ───────────────────────────────────────────────────────────
function Chip({ text, onClick }) {
  return (
    <button onClick={onClick}
      className="text-left text-xs px-3 py-2 rounded-xl border border-white/10 bg-white/5 hover:bg-white/10 text-gray-300 hover:text-white transition-all leading-snug">
      {text}
    </button>
  )
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState(null)
  const [suggestions, setSuggestions] = useState([])
  const [syncing, setSyncing] = useState(false)
  const [seeding, setSeeding] = useState(false)
  const [showMenu, setShowMenu] = useState(false)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, loading])

  useEffect(() => {
    api.get('/status').then(r => setStatus(r.data)).catch(() => {})
    api.get('/suggestions').then(r => setSuggestions(r.data.questions)).catch(() => {})
  }, [])

  const sendMessage = useCallback(async (text) => {
    const userText = (text ?? input).trim()
    if (!userText || loading) return
    setInput('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'

    const newMessages = [...messages, { role: 'user', content: userText }]
    setMessages(newMessages)
    setLoading(true)

    // Add empty assistant message that we'll fill in as tokens stream
    setMessages(prev => [...prev, { role: 'assistant', content: '' }])

    try {
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: newMessages }),
      })

      if (!response.ok) {
        const err = await response.json().catch(() => ({}))
        throw new Error(err.detail || `HTTP ${response.status}`)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      setLoading(false)  // hide typing dots once streaming starts

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() // keep incomplete last line

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const chunk = line.slice(6)
          if (chunk === '[DONE]') break
          if (chunk.startsWith('[ERROR]')) {
            setMessages(prev => {
              const updated = [...prev]
              updated[updated.length - 1] = { role: 'assistant', content: `⚠️ ${chunk.slice(8)}` }
              return updated
            })
            break
          }
          // Append each token to the last assistant message
          setMessages(prev => {
            const updated = [...prev]
            updated[updated.length - 1] = {
              role: 'assistant',
              content: updated[updated.length - 1].content + chunk
            }
            return updated
          })
        }
      }
    } catch (e) {
      setLoading(false)
      setMessages(prev => {
        const updated = [...prev]
        updated[updated.length - 1] = { role: 'assistant', content: `⚠️ ${e.message || 'Something went wrong.'}` }
        return updated
      })
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }, [input, messages, loading])

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  const refreshData = async () => {
    const [s, q] = await Promise.allSettled([api.get('/status'), api.get('/suggestions')])
    if (s.status === 'fulfilled') setStatus(s.value.data)
    if (q.status === 'fulfilled') setSuggestions(q.value.data.questions)
  }

  const handleSeedDemo = async () => {
    setSeeding(true); setShowMenu(false)
    try {
      await api.post('/seed-demo')
      await refreshData()
      setMessages([{ role: 'assistant', content: 'Demo data loaded — 12 months of business transactions are ready. What would you like to explore?' }])
    } catch { } finally { setSeeding(false) }
  }

  const handleSync = async () => {
    setSyncing(true); setShowMenu(false)
    try {
      await api.post('/sync', {})
      await refreshData()
      setMessages(prev => [...prev, { role: 'assistant', content: 'Synced successfully from Tally Prime. Your data is now up to date.' }])
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: `⚠️ ${e.response?.data?.detail || 'Sync failed.'}` }])
    } finally { setSyncing(false) }
  }

  const isEmpty = messages.length === 0

  return (
    <div className="flex flex-col h-screen max-w-2xl mx-auto" onClick={() => setShowMenu(false)}>

      {/* Header */}
      <header className="flex items-center justify-between px-5 py-4 border-b border-white/5 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-700 flex items-center justify-center text-sm font-bold select-none">
            M
          </div>
          <div>
            <div className="font-semibold text-sm">Margdarshak</div>
            <div className="text-xs text-gray-500">Your business advisor</div>
          </div>
        </div>

        <div className="flex items-center gap-4">
          {/* Status */}
          {status && (
            <div className="flex items-center gap-2 text-xs text-gray-600">
              {status.tally_connected
                ? <Wifi size={11} className="text-emerald-400" />
                : <WifiOff size={11} />}
              {status.has_data && <span>{status.voucher_count.toLocaleString()} records</span>}
            </div>
          )}

          {/* Menu */}
          <div className="relative" onClick={e => e.stopPropagation()}>
            <button onClick={() => setShowMenu(v => !v)}
              className="flex items-center gap-1 text-xs text-gray-400 hover:text-white px-2 py-1.5 rounded-lg hover:bg-white/5 transition-colors">
              <span>Data</span> <ChevronDown size={11} />
            </button>
            {showMenu && (
              <div className="absolute right-0 top-9 w-44 bg-[#1c1c1c] border border-white/10 rounded-xl shadow-2xl z-50 overflow-hidden">
                <button onClick={handleSeedDemo} disabled={seeding}
                  className="w-full flex items-center gap-2.5 px-4 py-3 text-sm text-gray-300 hover:bg-white/5 hover:text-white transition-colors disabled:opacity-40 text-left">
                  <Database size={13} />{seeding ? 'Loading…' : 'Load demo data'}
                </button>
                <div className="border-t border-white/5" />
                <button onClick={handleSync} disabled={syncing || !status?.tally_connected}
                  className="w-full flex items-center gap-2.5 px-4 py-3 text-sm text-gray-300 hover:bg-white/5 hover:text-white transition-colors disabled:opacity-40 text-left">
                  <RefreshCw size={13} className={syncing ? 'animate-spin' : ''} />
                  {syncing ? 'Syncing…' : 'Sync from Tally'}
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-5">

        {/* Empty state */}
        {isEmpty && (
          <div className="flex flex-col items-center justify-center min-h-full gap-8 pb-6 text-center">
            <div>
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-700 flex items-center justify-center text-2xl font-bold mx-auto mb-5 shadow-lg shadow-emerald-900/40">
                M
              </div>
              <h1 className="text-2xl font-semibold mb-2">Margdarshak</h1>
              <p className="text-gray-500 text-sm max-w-xs mx-auto">
                Ask me anything about your business — cash flow, profits, collections, strategy.
              </p>
            </div>

            {!status?.has_data && (
              <p className="text-amber-400/80 text-sm">
                No data yet —{' '}
                <button onClick={handleSeedDemo} className="underline underline-offset-2 hover:text-amber-300">
                  load demo data
                </button>{' '}
                from the Data menu above.
              </p>
            )}

            {!status?.api_key_configured && (
              <p className="text-red-400/80 text-sm">
                Set <code className="bg-white/8 px-1.5 py-0.5 rounded text-xs">ANTHROPIC_API_KEY</code> in <code className="bg-white/8 px-1.5 py-0.5 rounded text-xs">backend/.env</code>
              </p>
            )}

            {suggestions.length > 0 && status?.has_data && (
              <div className="w-full max-w-sm">
                <p className="text-xs text-gray-600 uppercase tracking-widest mb-3">Try asking</p>
                <div className="flex flex-col gap-2">
                  {suggestions.map((q, i) => <Chip key={i} text={q} onClick={() => sendMessage(q)} />)}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Message bubbles */}
        {messages.map((m, i) => (
          <div key={i} className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {m.role === 'assistant' && (
              <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-700 flex items-center justify-center text-xs font-bold flex-shrink-0 mt-0.5">
                M
              </div>
            )}
            <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm
              ${m.role === 'user'
                ? 'bg-emerald-700/70 text-white rounded-br-sm'
                : 'bg-[#1e1e1e] text-gray-100 rounded-bl-sm border border-white/5'}`}>
              {m.role === 'assistant' ? <Markdown text={m.content} /> : m.content}
            </div>
          </div>
        ))}

        {/* Typing */}
        {loading && (
          <div className="flex gap-2.5 justify-start">
            <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-700 flex items-center justify-center text-xs font-bold flex-shrink-0">
              M
            </div>
            <div className="bg-[#1e1e1e] border border-white/5 rounded-2xl rounded-bl-sm">
              <TypingDots />
            </div>
          </div>
        )}

        {/* Follow-up chips after 2nd response */}
        {messages.length === 2 && !loading && suggestions.length > 0 && (
          <div className="flex flex-col gap-2 pl-9">
            {suggestions.slice(0, 3).map((q, i) => <Chip key={i} text={q} onClick={() => sendMessage(q)} />)}
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-4 pb-5 pt-2 border-t border-white/5 flex-shrink-0">
        <div className="flex items-end gap-2 bg-[#1a1a1a] border border-white/8 rounded-2xl px-4 py-3 focus-within:border-emerald-500/40 transition-colors">
          <textarea
            ref={el => { inputRef.current = el; textareaRef.current = el }}
            value={input}
            onChange={e => {
              setInput(e.target.value)
              e.target.style.height = 'auto'
              e.target.style.height = Math.min(e.target.scrollHeight, 128) + 'px'
            }}
            onKeyDown={handleKey}
            placeholder="Ask about your business…"
            rows={1}
            className="flex-1 bg-transparent text-sm text-gray-100 placeholder-gray-700 resize-none outline-none leading-relaxed"
          />
          <button
            onClick={() => sendMessage()}
            disabled={!input.trim() || loading}
            className="w-8 h-8 flex items-center justify-center rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-25 disabled:cursor-not-allowed transition-colors flex-shrink-0 mb-0.5">
            <Send size={13} />
          </button>
        </div>
        <p className="text-center text-xs text-gray-700 mt-2">Enter to send · Shift+Enter for new line</p>
      </div>
    </div>
  )
}
