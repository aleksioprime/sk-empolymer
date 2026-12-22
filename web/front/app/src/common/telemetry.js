export function family(device) {
  if (device?.status?.kind === 'station' || device?.last_data?.metrics) return 'station'
  if (device?.last_seen || device?.last_data || device?.status?.board) return 'esp'
  return 'unknown'
}

export function familyName(device) {
  if (family(device) === 'station') return 'Исследовательская станция'
  if (family(device) === 'unknown') return 'Тип пока неизвестен'
  return device.status?.board?.toUpperCase?.() || 'Датчик ESP'
}

export const metrics = [
  ['co2', 'CO₂', 'ppm'], ['aqi', 'AQI прибора', 'из 5'], ['co', 'CO', 'ppm'],
  ['hcho', 'Формальдегид', 'мкг/м³'], ['tvoc', 'TVOC', 'мкг/м³'],
  ['pm03', 'PM0.3', 'мкг/м³'], ['pm1', 'PM1', 'мкг/м³'], ['pm25', 'PM2.5', 'мкг/м³'],
  ['pm10', 'PM10', 'мкг/м³'], ['battery_pct', 'Заряд MT15', '%'],
  ['activity_pct', 'Движение', '%'], ['objects', 'Видимые объекты', 'шт.'],
  ['free_gib', 'Свободно', 'ГиБ'], ['fps', 'Камера', 'кадр/с'], ['brightness_pct', 'Яркость', '%'],
].map(([field, title, unit]) => ({field, title, unit, color: '#097969'}))

export const displayValue = (n) => Number.isFinite(n)
  ? n.toLocaleString('ru-RU', {maximumFractionDigits: 4}) : '—'

const virtualNames = new Map([
  ['virtual', 'Датчик № 1'],
  ['demo-esp', 'Датчик № 2'],
  ['demo-station', 'Станция № 3'],
])

export function deviceTitle(device) {
  return device.status?.demo ? (virtualNames.get(device.name) ?? device.name) : device.name
}
