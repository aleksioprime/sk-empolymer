<template>
  <v-app-bar flat :height="compact ? 82 : 88" class="masthead" color="#0d2735">
    <div class="bar-inner">
      <v-btn v-if="compact" class="nav-toggle" aria-label="Меню" :aria-expanded="drawer" @keydown.esc="drawer = false" icon="mdi-menu" variant="text"
        size="small" @click="drawer = !drawer" />
      <router-link :to="{ name: 'devices' }" class="identity">
        <img src="/empolymer.svg" alt="" width="50" height="50" />
        <span class="brand">
          <strong>Ем<span>Полимер</span></strong>
          <span class="purpose">Мониторинг биореакторов и школьных лабораторий</span>
        </span>
      </router-link>

      <nav v-if="!compact" aria-label="Разделы сайта">
        <router-link v-for="item in nav" :key="item.name" :to="{name: item.name}"
          :class="{selected: $route.name === item.name || (item.name === 'devices' && $route.name === 'device')}">
          <v-icon size="19">{{ item.icon }}</v-icon>
          {{ item.title }}
        </router-link>
      </nav>

      <div class="account">
        <v-tooltip location="bottom" :text="connectionInfo.hint">
          <template #activator="{ props }">
            <span v-bind="props" role="status" tabindex="0" class="signal" :class="deviceStore.connection"
              :aria-label="connectionInfo.text">
              <v-icon :size="deviceStore.connection === 'live' ? 9 : 17">{{ connectionInfo.icon }}</v-icon>
              <span>{{ connectionInfo.text }}</span>
            </span>
          </template>
        </v-tooltip>
        <v-menu>
          <template #activator="{ props }">
            <v-btn v-bind="props" class="account-button" aria-label="Меню профиля"
              icon="mdi-account-outline" variant="text" size="small" />
          </template>
          <v-list density="compact">
            <v-list-item :subtitle="authStore.user?.email" :title="userName" />
            <v-divider />
            <v-list-item prepend-icon="mdi-account" title="Профиль" :to="{ name: 'profile' }" />
            <v-list-item prepend-icon="mdi-logout" title="Выйти" @click="logout" />
          </v-list>
        </v-menu>
      </div>
    </div>
  </v-app-bar>

  <v-navigation-drawer v-if="compact" v-model="drawer" temporary @keydown.esc="drawer = false">
    <v-list nav>
      <v-list-item v-for="item in nav" :key="item.name" :to="{ name: item.name }" :prepend-icon="item.icon"
        :title="item.title" />
    </v-list>
  </v-navigation-drawer>

  <v-main>
    <v-banner v-if="deviceStore.connection === 'offline'" color="error" icon="mdi-cloud-off-outline" lines="one"
      class="text-body-2">
      Нет связи с сервером.
      <template v-if="deviceStore.lastUpdate">Показаны данные на {{ formatTime(deviceStore.lastUpdate) }} - </template>
      страница обновится сама, когда связь восстановится.
    </v-banner>
    <v-container class="py-6" style="max-width: 1400px">
      <router-view />
    </v-container>
  </v-main>
</template>

<script setup>
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useDisplay } from 'vuetify'
import { useRouter } from 'vue-router'

import { useAuthStore } from "@/stores/auth";
import { useDeviceStore } from "@/stores/device";
import { formatTime } from '@/common/helpers/format';

const router = useRouter()
const authStore = useAuthStore();
const deviceStore = useDeviceStore();
const drawer = ref(false)
const { smAndDown: compact } = useDisplay()
watch(compact, () => { drawer.value = false })

const canEdit = computed(() => authStore.user?.is_admin || authStore.user?.is_superuser);
const userName = computed(() =>
  [authStore.user?.first_name, authStore.user?.last_name].filter(Boolean).join(' ') || authStore.user?.username
);

const nav = computed(() => [
  { name: 'devices', title: 'Устройства', icon: 'mdi-view-dashboard-outline' },
  ...(canEdit.value ? [{ name: 'users', title: 'Пользователи', icon: 'mdi-account-group-outline' }] : []),
]);

const CONNECTION = {
  connecting: { text: 'Подключение…', icon: 'mdi-loading mdi-spin', hint: 'Подключение к серверу' },
  live: { text: 'Онлайн', icon: 'mdi-circle', hint: 'Данные обновляются сразу, как приходят с устройств' },
  polling: { text: 'Обновление раз в 10 с', icon: 'mdi-sync', hint: 'Живой канал недоступен - данные запрашиваются раз в 10 секунд' },
  offline: { text: 'Нет связи', icon: 'mdi-cloud-off-outline', hint: 'Сервер недоступен - показаны последние полученные данные' },
};
const connectionInfo = computed(() => CONNECTION[deviceStore.connection] || CONNECTION.connecting);

onMounted(() => deviceStore.startLive());
onUnmounted(() => deviceStore.stopLive());

const logout = async () => {
  deviceStore.stopLive();
  await authStore.logout();
  router.push({ name: 'login' });
};
</script>

<style scoped>
.masthead {
  background: linear-gradient(110deg, #102637, #103943 64%, #08594f) !important;
  color: #fff !important;
  box-shadow: 0 3px 14px #14374716 !important;
}
.bar-inner, .identity, nav, nav a, .account, .signal {display: flex; align-items: center}
.bar-inner {width: 100%; max-width: 1400px; margin: auto; padding: 0 16px; gap: 24px}
.identity, nav a {text-decoration: none; color: inherit}
.identity {margin-right: auto; gap: 14px; min-width: 0}
.identity img {padding: 4px; background: #fff; border-radius: 16px}
.brand {display: grid; gap: 4px}
.brand strong {font-size: 26px; letter-spacing: -.85px; line-height: 1.05; font-weight: 800}
.brand strong span {color: #77f1c7}
.purpose {color: #d3e8ec; font-size: 14px; line-height: 1.25}
nav {gap: 4px; height: 100%}
nav a {gap: 8px; padding: 10px 14px; border-radius: 11px; font-size: 14px; font-weight: 500; color: #e3f1f3}
nav a:hover, .account-button:hover {background: #ffffff14}
nav a.selected {color: #a4ffdf; background: #79ffcf1c}
.account {gap: 19px; border-left: 1px solid #ffffff36; padding-left: 22px}
.account-button {border: 1px solid #ffffff47; background: #ffffff0f}
.signal {gap: 9px; color: #e3f1f3; font-size: 13px; font-weight: 500}
.signal.live .v-icon {color: #6affc3; border-radius: 50%; box-shadow: 0 0 0 4px #6affc320}
.signal.polling {color: #ffe193}
.signal.offline {color: #ffb6ad}
.masthead :focus-visible {outline: 2px solid #9af9d9; outline-offset: 3px}
@media (max-width: 1110px) {
  .bar-inner {gap: 10px}
  .account {gap: 14px; padding-left: 16px}
  nav a {padding: 9px}
  .signal:not(.live) span {display: none}
}
@media (max-width: 959.98px) {
  .bar-inner {padding: 0 12px; gap: 9px}
  .nav-toggle {margin-left: -6px}
  .identity {gap: 10px}
  .identity img {width: 42px; height: 42px; border-radius: 13px}
  .brand strong {font-size: 22px}
  .purpose {font-size: 13px}
  .account {padding-left: 0; border-left: none}
}
@media (max-width: 599.98px) {
  .bar-inner {gap: 5px}
  .signal span {display: none}
  .purpose {font-size: 12px; text-wrap: balance}
  .brand {gap: 3px}
  .brand strong {font-size: 20px}
  .identity {gap: 8px}
  .identity img {width: 37px; height: 37px; border-radius: 11px}
  .account {gap: 10px}
}
@media (max-width: 359.98px) {
  .bar-inner {padding: 0 6px}
  .identity img {width: 32px; height: 32px}
  .purpose {font-size: 11px}
  .account {gap: 7px}
}
</style>
