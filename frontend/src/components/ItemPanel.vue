<script setup>
import { shallowRef, ref, watch } from 'vue'
import { CalendarDays, MapPin, PackageCheck, Pencil, Tag, Trash2, UserRound } from '@lucide/vue'
import { api } from '../api'
import { useCampus } from '../campus'
import { fullDate, itemStatus, kindLabel } from '../ui'
import ItemPhoto from './ItemPhoto.vue'

const props = defineProps({ id: { type: Number, required: true } })
const { requireUser, show, close, refresh, handleError } = useCampus()
const item = shallowRef(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const remove = ref(false)

watch(() => props.id, async (id, _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  try {
    item.value = await api(`/items/${id}`, { signal: request.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

async function withdraw() {
  busy.value = true
  error.value = ''
  try {
    await api(`/items/${props.id}`, { method: 'DELETE' })
    refresh('物品已撤回')
    close()
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <p v-if="loading" role="status">正在加载物品…</p>
  <div v-else-if="item" class="detail-layout">
    <ItemPhoto :item="item" />
    <div class="detail-title">
      <div><span class="kind-pill" :class="item.kind">{{ kindLabel[item.kind] }}</span>
        <span class="status" :class="item.status">{{ itemStatus[item.status] }}</span></div>
      <h3>{{ item.title }}</h3>
    </div>
    <div class="detail-facts">
      <span><MapPin :size="17" />{{ item.location.name }}</span><span><CalendarDays :size="17" />{{ fullDate.format(new Date(item.occurred_at)) }}</span>
      <span><Tag :size="17" />{{ item.category.name }}</span><span><UserRound :size="17" />发布者 · {{ item.publisher }}</span>
    </div>
    <div class="detail-description"><h4>物品描述</h4><p>{{ item.description }}</p></div>
    <div v-if="remove" class="confirm-box">
      <p>撤回后，物品将从大厅隐藏，待审核认领也会结束。确认撤回这条发布？</p>
      <div class="form-actions"><button type="button" class="button secondary" @click="remove = false">返回</button>
        <button type="button" class="button danger" :disabled="busy" @click="withdraw">确认撤回</button></div>
    </div>
    <div v-else-if="item.status === 'open'" class="form-actions">
      <template v-if="item.owned">
        <button type="button" class="button secondary" @click="remove = true"><Trash2 :size="16" />撤回发布</button>
        <button type="button" class="button primary" @click="show('publish', { item })"><Pencil :size="16" />编辑发布</button>
      </template>
      <button v-else-if="item.kind === 'found'" type="button" class="button primary"
        @click="requireUser(() => show('apply', { item }))"><PackageCheck :size="17" />申请认领</button>
      <button v-else type="button" class="button primary" @click="requireUser(() => show('publish', { kind: 'found', hint: item }))">
        <PackageCheck :size="17" />登记对应拾获</button>
    </div>
  </div>
  <p v-if="error" class="form-error" role="alert">{{ error }}</p>
</template>
