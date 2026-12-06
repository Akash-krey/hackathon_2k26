export type Zone = {
  name: string
  demand: number
  supply: number
  loss: number
  intensity: number
}

export type Infrastructure = {
  id: string
  name: string
  type: 'Treatment plant' | 'Reservoir' | 'Pumping station' | 'Solar installation' | 'Distribution zone'
  zone: string
  status: 'Online' | 'Maintenance'
  throughput: number
  energy: number
  efficiency: number
  alerts: number
  lat: number
  lng: number
}

export type AlertItem = {
  id: string
  title: string
  description: string
  zone: string
  time: string
  severity: 'critical' | 'warning' | 'info'
  read: boolean
}

export const zones: Zone[] = [
  { name: 'All zones', demand: 228, supply: 250, loss: 8.6, intensity: 411 },
  { name: 'Mysuru', demand: 50, supply: 55, loss: 9.1, intensity: 411 },
  { name: 'Kodagu', demand: 24, supply: 27, loss: 11.1, intensity: 426 },
  { name: 'Hassan', demand: 34, supply: 37, loss: 8.1, intensity: 405 },
  { name: 'Shivamogga', demand: 48, supply: 52, loss: 7.7, intensity: 398 },
  { name: 'Uttara Kannada', demand: 35, supply: 38, loss: 7.9, intensity: 423 },
  { name: 'Vijayanagara', demand: 37, supply: 41, loss: 9.8, intensity: 415 },
]

export const dailySeries = Array.from({ length: 30 }, (_, index) => {
  const date = new Date(Date.now() - (29 - index) * 86400000)
  const seasonal = Math.sin(index * 0.58) * 5 + Math.cos(index * 0.21) * 2.5
  const water = 224 + seasonal + (index > 23 ? 2 : 0)
  const energy = 92 + Math.sin(index * 0.49) * 4 + Math.cos(index * 0.25) * 2
  return {
    day: date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    water: Number(water.toFixed(1)),
    energy: Number(energy.toFixed(1)),
    average: Number((water - 1.2).toFixed(1)),
    pumping: Number((energy * 0.55).toFixed(1)),
    treatment: Number((energy * 0.29).toFixed(1)),
    distribution: Number((energy * 0.16).toFixed(1)),
    renewable: Number((20 + Math.max(0, Math.sin(index * 0.47)) * 8).toFixed(1)),
    storage: Number((64 + Math.sin(index * 0.33) * 8 + Math.cos(index * 0.19) * 4).toFixed(1)),
    carbon: Number((energy * 0.338).toFixed(1)),
  }
})

export const monthlySeries = Array.from({ length: 12 }, (_, index) => ({
  day: new Date(2026, index, 1).toLocaleDateString('en-US', { month: 'short' }),
  water: Number((218 + Math.sin(index * 0.68) * 7 + index * 0.35).toFixed(1)),
  energy: Number((88 + Math.sin(index * 0.68) * 4 + index * 0.2).toFixed(1)),
  average: 224,
  pumping: 50,
  treatment: 27,
  distribution: 15,
  renewable: Number((19 + Math.max(0, Math.sin(index * 0.47)) * 8).toFixed(1)),
  storage: 64,
  carbon: 31,
}))

export const infrastructure: Infrastructure[] = [
  { id: 'DAM-001', name: 'Kabini Dam', type: 'Reservoir', zone: 'Mysuru', status: 'Online', throughput: 82, energy: 31.6, efficiency: 91, alerts: 0, lat: 11.9780265, lng: 76.3526024 },
  { id: 'DAM-002', name: 'Harangi Dam', type: 'Reservoir', zone: 'Kodagu', status: 'Online', throughput: 46, energy: 3.2, efficiency: 88, alerts: 0, lat: 12.4928663, lng: 75.9056999 },
  { id: 'DAM-003', name: 'Yagachi Dam', type: 'Reservoir', zone: 'Hassan', status: 'Online', throughput: 38, energy: 12.4, efficiency: 84, alerts: 1, lat: 13.1800852, lng: 75.8640326 },
  { id: 'DAM-004', name: 'Bhadra Dam', type: 'Reservoir', zone: 'Shivamogga', status: 'Online', throughput: 0, energy: 24.6, efficiency: 96, alerts: 0, lat: 13.7017834, lng: 75.6361301 },
  { id: 'DAM-005', name: 'Linganamakki Dam', type: 'Reservoir', zone: 'Shivamogga', status: 'Online', throughput: 61, energy: 9.5, efficiency: 89, alerts: 0, lat: 14.1758978, lng: 74.8464624 },
  { id: 'DAM-006', name: 'Kadra Dam', type: 'Reservoir', zone: 'Uttara Kannada', status: 'Online', throughput: 29, energy: 10.8, efficiency: 72, alerts: 1, lat: 14.9023924, lng: 74.3559965 },
  { id: 'DAM-007', name: 'Tungabhadra Dam', type: 'Reservoir', zone: 'Vijayanagara', status: 'Online', throughput: 35, energy: 2.6, efficiency: 86, alerts: 1, lat: 15.2635924, lng: 76.3336696 },
  { id: 'DAM-008', name: 'Supa Dam', type: 'Reservoir', zone: 'Uttara Kannada', status: 'Online', throughput: 71, energy: 27.1, efficiency: 89, alerts: 0, lat: 15.2761952, lng: 74.5269216 },
]

export const pumpRows = [
  { id: 'PMP-104', zone: 'Mysuru', hours: 18.4, energy: 12.4, efficiency: 84, status: 'Online' },
  { id: 'PMP-110', zone: 'Kodagu', hours: 17.2, energy: 11.8, efficiency: 91, status: 'Online' },
  { id: 'PMP-217', zone: 'Hassan', hours: 20.1, energy: 10.8, efficiency: 72, status: 'Maintenance' },
  { id: 'PMP-223', zone: 'Shivamogga', hours: 15.8, energy: 9.6, efficiency: 87, status: 'Online' },
  { id: 'PMP-231', zone: 'Uttara Kannada', hours: 16.9, energy: 9.4, efficiency: 89, status: 'Online' },
]

export const alerts: AlertItem[] = [
  { id: 'AL-2401', title: 'Potential leakage detected', description: 'Unaccounted flow above the 12% threshold.', zone: 'Mysuru', time: '12 min ago', severity: 'critical', read: false },
  { id: 'AL-2398', title: 'Abnormal pumping energy', description: 'PMP-217 running 18% above expected load.', zone: 'Hassan', time: '48 min ago', severity: 'warning', read: false },
  { id: 'AL-2394', title: 'Reservoir approaching low level', description: 'Reservoir storage at 38% capacity.', zone: 'Uttara Kannada', time: '1 hr ago', severity: 'warning', read: false },
  { id: 'AL-2389', title: 'High-demand window forecast', description: 'Demand may exceed baseline by 6% tomorrow.', zone: 'Kodagu', time: '3 hrs ago', severity: 'info', read: false },
]
