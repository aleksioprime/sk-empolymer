export function family(device) {
  if (device?.status?.kind === 'station' || device?.last_data?.metrics) return 'station'
  if (device?.last_seen || device?.last_data || device?.status?.board) return 'esp'
  return 'unknown'
}

export function familyName(device) {
  if (family(device) === 'station') return 'Исследования в классе'
  if (family(device) === 'unknown') return 'Тип пока неизвестен'
  return 'Биопереработка пластика'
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
  ['virtual', 'Биореактор № 1'],
  ['demo-esp', 'Биореактор № 2'],
  ['demo-station', 'Школьная лаборатория № 3'],
])

export function deviceTitle(device) {
  if (!device) return ''
  const {name, status} = device
  if (status?.demo && virtualNames.has(name)) return virtualNames.get(name)

  // Keep the MQTT identity unchanged for lookup, configuration and routing.
  const kind = family(device)
  if (kind === 'unknown') return name
  const label = kind === 'station' ? 'Школьная лаборатория' : 'Биореактор'
  const number = name.match(/^(?:station|lab|esp(?:8266|32)?|sensor|reactor|датчик|станция)[ _#№-]+0*(\d{1,8})$/i)
  if (number) return label + ' № ' + number[1]
  const generated = name.match(/^(?:station|esp(?:8266|32)?|sensor|датчик)[ _#№-]+(.+)$/i)
  if (generated) return label + ' · ' + generated[1]
  if (/^(?:esp(?:8266|32)?|датчик)$/i.test(name)) return label
  return name
}
