<template>
  <div class="overview-heading d-flex align-center flex-wrap ga-2 mb-4">
    <div>
      <h1 class="text-h5 text-sm-h4 font-weight-bold">Обзор устройств</h1>
      <div class="text-body-2 text-medium-emphasis">
        Обновлено {{ deviceStore.lastUpdate ? timeAgo(deviceStore.lastUpdate, now) : '…' }}
      </div>
    </div>
    <v-spacer />
    <MqttAccess v-if="canEdit" />
    <v-btn v-if="canEdit" color="primary" variant="flat" prepend-icon="mdi-plus" @click="formOpen = true">
      Добавить устройство
    </v-btn>
  </div>

  <div class="totals">
    <button v-for="tile in tiles" :key="tile.key" :aria-pressed="filter === tile.key"
      :class="{chosen:filter === tile.key}" @click="filter = filter === tile.key ? 'all' : tile.key">
      <v-icon :color="tile.color" size="22">{{ tile.icon }}</v-icon>
      <strong>{{ tile.value }}</strong><span>{{ tile.label }}</span>
    </button>
  </div>
  <div class="tools">
    <div class="families" aria-label="Тип устройства">
      <button v-for="(label,key) in kinds" :key="key" :aria-pressed="kind === key"
        @click="kind = key">{{ label }}</button>
    </div>
    <v-text-field v-model="search" prepend-inner-icon="mdi-magnify" placeholder="Название, логин или место"
      density="compact" variant="outlined" bg-color="white" rounded="lg" hide-details clearable />
  </div>

  <!-- Загрузка и пустые состояния -->
  <v-row v-if="!deviceStore.loaded && !deviceStore.error">
    <v-col v-for="n in 3" :key="n" cols="12" sm="6" lg="6" xl="4"><v-skeleton-loader type="card" /></v-col>
  </v-row>

  <v-alert v-else-if="deviceStore.error && !deviceStore.devices.length" type="error" variant="tonal">
    {{ deviceStore.error }}. Повторим автоматически через несколько секунд.
  </v-alert>

  <v-card v-else-if="!deviceStore.devices.length" class="text-center pa-8">
    <v-icon size="56" color="primary" class="mb-3">mdi-access-point-network</v-icon>
    <div class="text-h6 mb-2">Устройств пока нет</div>
    <div class="text-body-2 text-medium-emphasis mx-auto" style="max-width: 520px">
      Подключите биореактор или школьную лабораторию к MQTT. После первого сообщения устройство появится здесь при включённой авторегистрации.
    </div>
  </v-card>

  <div v-else-if="!visible.length" class="text-medium-emphasis text-center py-8">
    Нет устройств по выбранному фильтру
  </div>

  <v-row v-else>
    <v-col v-for="device in visible" :key="device.id" cols="12" sm="6" lg="6" xl="4">
      <DeviceCard :device="device" :now="now" />
    </v-col>
  </v-row>

  <DeviceFormDialog v-model="formOpen" @saved="(d) => router.push({ name: 'device', params: { id: d.id } })" />
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import DeviceCard from '@/components/DeviceCard.vue'
import MqttAccess from '@/components/MqttAccess.vue'
import DeviceFormDialog from '@/components/DeviceFormDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { useDeviceStore } from '@/stores/device'
import { deviceTitle, family, familyName } from '@/common/telemetry'
import { sortDevices } from '@/common/deviceState'
import { timeAgo } from '@/common/helpers/format'
import { useNow } from '@/composables/useNow'

const router = useRouter()
const authStore = useAuthStore()
const deviceStore = useDeviceStore()
const now = useNow()

const canEdit = computed(() => authStore.user?.is_admin || authStore.user?.is_superuser)
const formOpen = ref(false)
const filter = ref('all')
const search = ref('')
const kind = ref('all')
const kinds = { all: 'Все типы', station: 'Школьные лаборатории', esp: 'Биореакторы' }

const tiles = computed(() => {
  const s = deviceStore.summary
  return [
    { key: 'all', label: 'Всего устройств', value: s.total, icon: 'mdi-devices', color: 'primary' },
    { key: 'online', label: 'На связи', value: s.online, icon: 'mdi-access-point', color: 'success' },
    { key: 'warning', label: 'Требуют внимания', value: s.warning, icon: 'mdi-alert', color: 'warning' },
    { key: 'offline', label: 'Нет связи', value: s.offline, icon: 'mdi-wifi-off', color: 'error' },
  ]
})

const visible = computed(() => {
  const query = (search.value || '').trim().toLowerCase()
  return sortDevices(deviceStore.devices).filter((d) => {
    if (kind.value !== 'all' && family(d) !== kind.value) return false
    if (filter.value === 'online' && !d.online) return false
    if (['warning', 'offline'].includes(filter.value) && d.state !== filter.value) return false
    if (!query) return true
    return [deviceTitle(d), familyName(d), d.name, d.description, d.location].some((text) => text?.toLowerCase().includes(query))
  })
})
</script>

<style scoped>
.totals {display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.totals button {display:grid;grid-template-columns:auto 1fr;align-items:center;gap:2px 14px;padding:15px 20px;text-align:left;background:white;border-radius:16px;border:1px solid #dae5e7}
.totals button.chosen {border-color:#097569;box-shadow:inset 0 0 0 1px #097569;background:#e9f8f3}
.totals strong {font-size:29px;line-height:1.15}
.totals span {grid-column:2;font-size:14px;color:#425969}
.totals .v-icon {grid-row:span 2}
.tools,.families {display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.tools {justify-content:space-between;margin:26px 0 18px;gap:14px}
.tools .v-input {flex:1 1 230px;max-width:350px}
.families button {padding:8px 18px;border-radius:24px;color:#475f6e;font-size:14px;font-weight:600}
.families button[aria-pressed=true] {background:#143747;color:white}
@media(max-width:810px){.totals {grid-template-columns:repeat(2,1fr);gap:8px}.totals button {padding:12px;gap:4px 9px}.totals span {font-size:12px}.families button{padding:7px 12px}.tools .v-input {max-width:none}}
@media (max-width: 599px) {
  .overview-heading > div:first-child {width:100%}
  .overview-heading :deep(.v-spacer) {display:none}
  .overview-heading :deep(.v-btn) {flex:1; padding-inline:6px; font-size:13px}
  .families {display:grid; grid-template-columns:auto 1fr auto; width:100%; gap:2px}
  .families button {padding:8px 6px; font-size:13px; line-height:1.2}
}
@media (max-width: 359px) {
  .overview-heading :deep(.v-btn) {font-size:12px}
  .overview-heading :deep(.v-btn__prepend) {display:none}
  .families button {font-size:12px}
}
</style>
