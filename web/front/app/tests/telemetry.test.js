import test from 'node:test'
import assert from 'node:assert/strict'
import { deviceTitle, familyName, family } from '../src/common/telemetry.js'

test('names describe equipment and keep original MQTT identifiers', () => {
  for (const [name, status, title] of [
    ['virtual', {demo:true, sensor:true}, 'Биореактор № 1'],
    ['demo-esp', {demo:true, board:'esp32'}, 'Биореактор № 2'],
    ['demo-station', {demo:true, kind:'station'}, 'Школьная лаборатория № 3'],
    ['station-01', {kind:'station'}, 'Школьная лаборатория № 1'],
    ['esp8266-05', {board:'esp8266'}, 'Биореактор № 5'],
    ['station-abcd0123456789ef', {kind:'station'}, 'Школьная лаборатория · abcd0123456789ef'],
    ['north', {board:'esp32'}, 'north'],
  ]) {
    const device = Object.freeze({name, status, last_seen: '2026-01-01'})
    assert.equal(deviceTitle(device), title)
    assert.doesNotMatch(familyName(device), /esp|датчик/i)
    assert.equal(device.name, name)
  }
})

test('wait for telemetry before classifying new devices', () => {
  assert.equal(family({name:'north'}), 'unknown')
  assert.equal(family({last_data:{metrics:{co2:420}}}), 'station')
  assert.equal(family({last_data:{temperature:22}}), 'esp')
})
