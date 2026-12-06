export type LeakNode = { id: string; x: number; y: number; drop: number }
export type LeakLink = { id: string; x1: number; y1: number; x2: number; y2: number }
export type LeakVisual = {
  source: string
  units: { pressure: string; leak_area: string; leak_flow: string; energy: string }
  nodes: LeakNode[]
  links: LeakLink[]
  leak_node: string
  suspect: { id: string; drop: number }
  persistence: { saved: boolean; error: string | null }
  hours: number[]
  normal_pressure: number[]
  leaking_pressure: number[]
  m3_day: number
  kwh_day: number
  leak_area: number
}

export type LeakAlert = {
  id: number
  created_at: string | null
  leak_node: string
  suspect_node: string
  leak_area: number
  m3_day: number
  kwh_day: number
}

export type LeakAlertsResponse = {
  alerts: LeakAlert[]
  available: boolean
  error: string | null
}

const apiBase = import.meta.env.VITE_LEAK_API_URL
  || (window.location.port === '8080' ? `${window.location.protocol}//${window.location.hostname}:8000` : '')

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${apiBase}${path}`)
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(body?.detail || `Leak detection request failed (${response.status}).`)
  }
  return response.json() as Promise<T>
}

export function fetchLeakVisual(leakArea: number, leakNode = 'J3'): Promise<LeakVisual> {
  const params = new URLSearchParams({
    leak_area: String(leakArea),
    leak_node: leakNode,
  })
  return getJson(`/leak-visual?${params}`)
}

export function fetchLeakAlerts(limit = 8): Promise<LeakAlertsResponse> {
  return getJson(`/leak-alerts?limit=${limit}`)
}
