<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight, Bell, CircleAlert, ClipboardList, Sparkles } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useCampus } from '../campus'
import { claimStatus, fullDate } from '../ui'

const route = useRoute()
const { show, change, syncNotifications, handleError } = useCampus()
const rows = ref([])
const busy = ref(true)
const error = ref('')
const retries = ref(0)
const pages = {
  'my-claims': { api: '/claims/mine', icon: ClipboardList, empty: '还没有认领申请', subtitle: '查看提交的申请、审核结果和交接记录。' },
  matches: { api: '/matches', icon: Sparkles, empty: '暂无匹配线索', subtitle: '根据分类、名称、地点和时间为你的发布寻找相似物品。' },
  notifications: { api: '/notifications', icon: Bell, empty: '暂无消息通知', subtitle: '查看认领进度、匹配线索及待处理事项。' },
}
const page = computed(() => pages[route.name])

watch([page, change, retries], async ([config], _, onCleanup) => {
  if (!config) return
  const request = new AbortController()
  onCleanup(() => request.abort())
  busy.value = true
  error.value = ''
  rows.value = []
  try {
    const result = await api(config.api, { signal: request.signal })
    rows.value = result.results || result
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    if (!request.signal.aborted) busy.value = false
  }
}, { immediate: true })

async function openNotice(notice) {
  if (!notice.read) {
    try {
      await api(`/notifications/${notice.id}/read`, { method: 'PATCH' })
      notice.read = true
      syncNotifications()
    } catch (failure) {
      error.value = failure.message
      handleError(failure)
      return
    }
  }
  if (notice.claim_id) show('claim', { id: notice.claim_id })
  else if (notice.item_id) show('item', { id: notice.item_id })
}
</script>

<template>
  <section v-if="page" class="subpage">
    <div class="section-heading"><div><h1>{{ route.meta.title }}</h1><p>{{ page.subtitle }}</p></div></div>
    <div v-if="error" class="empty-state compact">
      <span class="empty-icon"><CircleAlert :size="24" /></span><h3>{{ error }}</h3>
      <button type="button" class="button secondary" @click="retries++">重试</button>
    </div>
    <div v-else-if="busy" class="empty-state compact" role="status">正在加载…</div>
    <div v-else-if="!rows.length" class="empty-state compact">
      <span class="empty-icon"><component :is="page.icon" :size="25" /></span><h3>{{ page.empty }}</h3>
      <RouterLink v-if="route.name !== 'notifications'" class="button secondary" to="/">浏览物品</RouterLink>
    </div>
    <div v-else class="records">
      <template v-if="route.name === 'my-claims'">
        <button v-for="row in rows" :key="row.id" class="record" type="button" @click="show('claim', { id: row.id })">
          <span class="record-icon"><ClipboardList :size="20" /></span>
          <span class="record-copy"><strong>{{ row.title }}</strong><small>提交于 {{ fullDate.format(new Date(row.created_at)) }}</small></span>
          <span class="status" :class="row.status">{{ claimStatus[row.status] }}</span><ArrowRight :size="17" />
        </button>
      </template>
      <template v-else-if="route.name === 'matches'">
        <div v-for="row in rows" :key="row.id" class="record match-record">
          <span class="record-icon"><Sparkles :size="20" /></span>
          <span class="record-copy"><strong>{{ row.lost.title }} ↔ {{ row.found.title }}</strong>
            <small>{{ row.lost.location.name }} · {{ row.found.location.name }}</small></span>
          <span class="status approved">{{ row.score }} 分</span>
          <button class="button secondary" type="button" @click="show('item', { id: row.lost.owned ? row.found.id : row.lost.id })">查看线索<ArrowRight :size="16" /></button>
        </div>
      </template>
      <template v-else>
        <button v-for="row in rows" :key="row.id" class="record notice-record" type="button" @click="openNotice(row)">
          <span class="record-icon"><Bell :size="20" /></span>
          <span class="record-copy"><strong>{{ row.title }}</strong><span>{{ row.body }}</span><small>{{ fullDate.format(new Date(row.created_at)) }}</small></span>
          <span v-if="!row.read" class="status pending">未读</span>
          <ArrowRight v-if="row.claim_id || row.item_id" :size="17" />
        </button>
      </template>
    </div>
  </section>
</template>
