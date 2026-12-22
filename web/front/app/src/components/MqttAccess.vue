<template>
  <v-btn variant="tonal" color="primary" prepend-icon="mdi-key-outline" @click="open = true">Доступ MQTT</v-btn>
  <v-dialog v-model="open" max-width="510" :persistent="!!pair || busy" @after-leave="clear">
    <v-card rounded="lg" class="pa-6">
      <h2 class="text-h5 font-weight-bold mb-3">Подключение школьной лаборатории</h2>
      <p v-if="!pair">Создайте отдельный логин и постоянный пароль брокера для одной школьной лаборатории.
        Эти данные не подходят для входа на сайт.</p>
      <v-alert v-if="error" type="error" variant="tonal" class="my-3">{{ error }}</v-alert>
      <template v-if="pair">
        <v-alert v-if="ready" type="success" variant="tonal" class="mb-4">Доступ готов. Сохраните пароль сейчас. После закрытия окна он больше не появится.</v-alert>
        <p v-if="busy" class="mb-3">Ждём подтверждения брокера…</p>
        <p class="mb-3 text-body-2"><strong>Брокер</strong> · mqtt.skolhub.ru · 8883 · TLS<br>Логин совпадает с идентификатором лаборатории.</p>
        <v-text-field label="Логин MQTT" append-icon="mdi-content-copy" @click:append="copy(pair.name, 'Логин')" :model-value="pair.name" readonly hide-details class="mb-3" />
        <v-text-field label="Пароль MQTT" append-icon="mdi-content-copy" @click:append="copy(pair.password, 'Пароль')" :type="show ? 'text' : 'password'" :model-value="pair.password"
          :append-inner-icon="show ? 'mdi-eye-off' : 'mdi-eye'" @click:append-inner="show=!show" readonly hide-details />
        <small aria-live="polite">{{ copied }}</small>
        <p class="mt-3 text-body-2"><strong>Для управляющего лабораторией</strong><br>В общем менеджере откройте «Исследовательская станция» → «Мониторинг».
          Выберите устройство и введите оба значения. После первого сообщения найдите карточку по логину.</p>
      </template>
      <div class="d-flex justify-end ga-2 mt-5 flex-wrap">
        <v-btn variant="text" :disabled="busy" @click="open=false">{{ pair ? 'Закрыть' : 'Отмена' }}</v-btn>
        <v-btn v-if="!ready" color="primary" :loading="busy" @click="issue">{{ pair ? 'Повторить' : 'Создать доступ' }}</v-btn>
      </div>
    </v-card>
  </v-dialog>
</template>
<script setup>
import { ref } from 'vue'
import resources from '@/services/resources'

const open = ref(false), busy = ref(false), ready = ref(false), show = ref(false)
const pair = ref(null), error = ref('')
const copied = ref('')
async function copy(value, label) {
  try {
    await navigator.clipboard.writeText(value)
    copied.value = label + ' скопирован'
  } catch { copied.value = 'Выделите значение и скопируйте вручную' }
}
function clear() {
  copied.value = ''
  error.value = ''
  ready.value = show.value = false
  pair.value = null
}
const base64 = bytes => btoa(String.fromCharCode(...bytes))
async function generate() {
  const name = 'station-' + Array.from(crypto.getRandomValues(new Uint8Array(8)), b => b.toString(16).padStart(2, '0')).join('')
  const password = base64(crypto.getRandomValues(new Uint8Array(24))).replaceAll('+','-').replaceAll('/','_')
  const salt = crypto.getRandomValues(new Uint8Array(64))
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits'])
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', salt, iterations: 20000, hash: 'SHA-512' }, key, 512)
  // Mosquitto 2.1 password_file (-H sha512-pbkdf2). The password stays in this dialog.
  const verifier = ['$7', '20000', base64(salt), base64(new Uint8Array(bits))].join('$')
  return { name, password, verifier }
}
async function issue() {
  busy.value = true
  error.value = ''
  try {
    if (!window.crypto?.subtle) {
      error.value = 'Откройте мониторинг через HTTPS.'
      return
    }
    if (!pair.value) pair.value = await generate()
    const { name, verifier } = pair.value
    for (let i=0; i<20; i++) {
      const res = await resources.device.client.post('/api/v1/enrollment/', { name, verifier })
      if (res.data.state === 'ready') {
        ready.value = true
        return
      }
      await new Promise(resolve => setTimeout(resolve, 2000))
    }
    error.value = 'Нет ответа брокера. Сохраните данные и повторите проверку.'
  } catch (e) {
    error.value = ({403:'Требуются права администратора.',409:'Логин занят. Закройте окно и создайте другой доступ.',
      429:'Достигнут лимит выдачи. Повторите через час.',502:'Брокер отклонил запрос. Проверьте службу регистрации.',
      503:'Служба регистрации не настроена.'})[e.response?.status] || 'Не удалось получить подтверждение. Повторите проверку.'
  } finally { busy.value = false }
}
</script>
