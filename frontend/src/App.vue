<script setup>
import { defineAsyncComponent, onMounted, onUnmounted } from 'vue'
import { CheckCircle2 } from '@lucide/vue'
import { provideCampus } from './campus'
import AppShell from './components/AppShell.vue'

const DialogHost = defineAsyncComponent(() => import('./components/DialogHost.vue'))
const campus = provideCampus()
const { dialog, toast } = campus
let sessionTimer
onMounted(() => {
  campus.init()
  sessionTimer = setInterval(campus.touchSession, 15 * 60 * 1000)
  window.addEventListener('focus', campus.touchSession)
})
onUnmounted(() => {
  clearInterval(sessionTimer)
  window.removeEventListener('focus', campus.touchSession)
})
</script>

<template>
  <AppShell>
    <RouterView />
  </AppShell>
  <DialogHost v-if="dialog" :key="dialog.type" :dialog="dialog" />
  <Transition>
    <div v-if="toast" class="toast" role="status"><CheckCircle2 :size="19" />{{ toast }}</div>
  </Transition>
</template>
