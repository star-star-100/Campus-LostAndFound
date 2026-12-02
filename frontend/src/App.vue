<script setup>
import { onMounted } from 'vue'
import { CheckCircle2 } from '@lucide/vue'
import { provideCampus } from './campus'
import AppShell from './components/AppShell.vue'
import DialogHost from './components/DialogHost.vue'

const campus = provideCampus()
const { dialog, toast } = campus
onMounted(campus.init)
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
