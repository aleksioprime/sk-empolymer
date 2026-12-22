<template>
  <router-link :to="{ name: 'device', params: { id: device.id } }" :class="['instrument', device.state]">
    <div class="topline">
      <span class="family"><v-icon size="18">{{ station ? 'mdi-microscope' : 'mdi-recycle' }}</v-icon>
        {{ familyName(device) }}</span>
      <StateChip :device="device" />
    </div>
    <h2>{{ deviceTitle(device) }}</h2>
    <p class="location">
      <template v-if="status.demo">{{ ['Виртуальный прибор', device.location || device.description].filter(Boolean).join(' · ') }}</template>
      <template v-else>{{ device.location || device.description || 'Место не указано' }}</template>
    </p>
    <div class="readings" v-if="reading">
      <div v-for="m in values" :key="m.title">
        <small>{{ m.title }}</small>
        <strong :class="{outside: m.outside && device.online}">{{ displayValue(m.value) }}</strong>
        <span v-if="m.value != null"> {{ m.unit }}</span>
      </div>
    </div>
    <p v-else class="location my-5">Измерений пока нет</p>
    <div v-if="device.online && station" class="extras">
      <span><v-icon size="16">mdi-video-outline</v-icon> {{ status.camera ? 'Камера' : 'Нет кадра' }}</span>
      <span v-if="status.light_driver">{{ status.light ? 'Свет ' + status.brightness_pct + '%' : 'Свет выключен' }}</span>
      <span v-if="status.run_id">Опыт № {{ status.run_id }}</span>
      <span v-if="status.recording" class="text-error">● {{ status.recording === 'mp4' ? 'Видео' : 'Таймлапс' }}</span>
    </div>
    <div v-if="problem" :class="['problem', problem.level]">{{ problem.text }}
      <b v-if="device.problems.length > 1"> +{{ device.problems.length - 1 }}</b>
    </div>
    <footer><span>{{ device.last_seen ? 'Связь ' + timeAgo(device.last_seen, now) : 'Ожидание подключения' }}</span>
      <v-icon v-if="wifi" size="18" :title="wifi.text">{{ wifi.icon }}</v-icon>
      <v-icon v-if="!station && status.light" size="18">mdi-lightbulb-on</v-icon>
      <v-icon class="ms-auto" size="20">mdi-arrow-right</v-icon>
    </footer>
  </router-link>
</template>
<script setup>
import { computed } from 'vue'
import StateChip from '@/components/StateChip.vue'
import { deviceTitle, family, familyName, displayValue } from '@/common/telemetry'
import { timeAgo, wifiQuality } from '@/common/helpers/format'
const props = defineProps({device: {type: Object, required: true}, now: Number})
const status = computed(() => props.device.status || {})
const reading = computed(() => props.device.last_data)
const station = computed(() => family(props.device) === 'station')
const problem = computed(() => props.device.problems?.[0])
const wifi = computed(() => props.device.online && wifiQuality(status.value.rssi))
const values = computed(() => {
  const d = reading.value, t = props.device.thresholds
  const outside = (n, low, high) => n != null && (n < low || n > high)
  const result = [
    {title:'Температура', unit:'°C', value:d.temperature, outside:outside(d.temperature,t.temp_min,t.temp_max)},
    {title:'Влажность', unit:'%', value:d.humidity, outside:outside(d.humidity,t.hum_min,t.hum_max)},
  ]
  if (station.value) result.push({title:'CO₂',unit:'ppm',value:d.metrics?.co2})
  else if (d.battery != null) result.push({title:'Батарея',unit:'В',value:d.battery})
  return result
})
</script>
<style scoped>
.instrument { display:flex; flex-direction:column; height:100%; text-decoration:none; color:#162e3a; background:white;
  border:1px solid #dfe7ea; border-radius:20px; padding:20px; transition:box-shadow .2s, border-color .2s; }
.instrument:hover,.instrument:focus-visible {border-color:#57a69a;box-shadow:0 10px 24px #10372d12}
.topline,.extras,footer,.family {display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.topline {justify-content:space-between}
.family {color:#116c64;font-size:13px;font-weight:600;gap:5px}
h2 {font-size:23px;letter-spacing:-.6px;margin-top:12px;overflow-wrap:anywhere}
.location,small,footer {color:#566a77;font-size:13px;overflow-wrap:anywhere}
.readings {display:flex;gap:8px;margin:17px 0;flex-wrap:wrap}
.readings div {flex:1;background:#f2f7f7;padding:10px;border-radius:12px;white-space:nowrap;font-size:13px}
.readings small {display:block;font-size:12px}
.readings strong {font-variant-numeric:tabular-nums;font-size:23px}
.outside {color:#af5014}
.offline .readings {color:#667580}
.extras {font-size:13px;margin-bottom:15px;column-gap:14px}
.problem {border-radius:10px;padding:10px 12px;font-size:13px;margin-bottom:15px;background:#fff3dd;color:#834308}
.problem.error {background:#fff0ee;color:#a33027}
.problem.info {background:#ecf5ff;color:#185789}
footer {margin-top:auto;padding-top:12px;border-top:1px solid #e6ecee}
@media(max-width:480px){.instrument {padding:14px}.readings div {padding:8px}.readings strong {font-size:19px}}
</style>
