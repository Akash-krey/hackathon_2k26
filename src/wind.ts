export type WindForecastPoint = {
  ts: string
  wind_speed: number
  wind_power_index: number
  clean_score: number
  available_mwh: number
}

export type WindForecastResponse = {
  source: string
  model_version: string
  forecast: WindForecastPoint[]
}

export type WindRecommendation = {
  ts: string
  pumps: number
  volume_ml: number
  clean_score: number
  tank_level_ml: number
  pressure_bar: number
  treatment_mwh: number
}

export type WindRecommendationResponse = {
  source: string
  high_wind_pumping_percent: number
  grid_energy_avoided_mwh: number
  schedule: WindRecommendation[]
}

export type RecommendationInputs = {
  demandMl: number
  pumpCount: number
  pumpCapacityMlDay: number
  reservoirCapacityMl: number
  reservoirLevelMl: number
  reservePercent: number
  pressureMinBar: number
  pressureMaxBar: number
  turbineCapacityMw: number
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(body?.detail || `Wind service request failed (${response.status}).`)
  }
  return response.json() as Promise<T>
}

export function fetchWindForecast(horizonHours = 48): Promise<WindForecastResponse> {
  return request('/forecast-wind', {
    method: 'POST',
    body: JSON.stringify({ latitude: 40.748, longitude: -73.985, horizon_hours: horizonHours, turbine_capacity_mw: 2 }),
  })
}

export function fetchWindRecommendations(input: RecommendationInputs): Promise<WindRecommendationResponse> {
  const params = new URLSearchParams({
    demand_ml_per_day: String(input.demandMl),
    pump_count: String(input.pumpCount),
    pump_capacity_ml_day: String(input.pumpCapacityMlDay),
    reservoir_capacity_ml: String(input.reservoirCapacityMl),
    reservoir_level_ml: String(input.reservoirLevelMl),
    reserve_percent: String(input.reservePercent),
    pressure_min_bar: String(input.pressureMinBar),
    pressure_max_bar: String(input.pressureMaxBar),
    turbine_capacity_mw: String(input.turbineCapacityMw),
  })
  return request(`/recommendations?${params}`)
}

export function createDemoWindForecast(now = new Date()): WindForecastPoint[] {
  const currentHour = new Date(now)
  currentHour.setMinutes(0, 0, 0)
  return Array.from({ length: 48 }, (_, index) => {
    const ts = new Date(currentHour.getTime() + index * 60 * 60 * 1000)
    const hour = ts.getHours()
    const cycle = Math.sin((hour - 3) / 24 * Math.PI * 2 + Math.floor(index / 24) * 0.7)
    const windSpeed = Math.max(1.2, 7.5 + cycle * 3.2 + Math.sin(index * 0.41) * 1.4)
    const powerIndex = Math.min(100, Math.max(0, ((windSpeed - 3) / 9) ** 3 * 100))
    return {
      ts: ts.toISOString(),
      wind_speed: Number(windSpeed.toFixed(1)),
      wind_power_index: Number(powerIndex.toFixed(1)),
      clean_score: Number(powerIndex.toFixed(1)),
      available_mwh: Number((2 * powerIndex / 100).toFixed(2)),
    }
  })
}
