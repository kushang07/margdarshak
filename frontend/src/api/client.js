import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

const inr = (n) => {
  if (n === null || n === undefined) return '—'
  const abs = Math.abs(n)
  if (abs >= 1_00_00_000) return `₹${(n / 1_00_00_000).toFixed(2)} Cr`
  if (abs >= 1_00_000) return `₹${(n / 1_00_000).toFixed(2)} L`
  if (abs >= 1000) return `₹${(n / 1000).toFixed(1)} K`
  return `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
}

export { api, inr }
