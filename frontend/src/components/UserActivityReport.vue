<script setup>
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { claimStatus, fullDate } from '../ui'

const props = defineProps({ account: { type: Object, required: true } })
const emit = defineEmits(['close', 'error'])
const data = ref(null)
const error = ref('')
const panel = ref(null)
const metrics = [
  { key: 'lost_count', label: '寻物发布' },
  { key: 'found_count', label: '招领发布' },
  { key: 'claim_count', label: '认领申请' },
  { key: 'completed_count', label: '已完成认领' },
]

watch(() => props.account.id, async (id, _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  data.value = null
  error.value = ''
  try {
    data.value = await api(`/admin/reports/users/${id}`, { signal: request.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      emit('error', failure)
    }
  }
}, { immediate: true })
onMounted(() => panel.value?.focus())
</script>

<template>
  <section ref="panel" class="chart-card user-activity" aria-labelledby="activity-title" tabindex="-1">
    <div class="section-heading">
      <div><h2 id="activity-title">{{ account.name }}的活动</h2><p>@{{ account.username }}</p></div>
      <button class="button secondary" type="button" @click="emit('close')">关闭报告</button>
    </div>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <p v-else-if="!data" role="status">正在加载活动…</p>
    <template v-else>
      <dl class="summary-grid activity-summary">
        <div v-for="metric in metrics" :key="metric.key" class="summary-tile">
          <div><dt>{{ metric.label }}</dt><dd>{{ data[metric.key] }}</dd></div>
        </div>
      </dl>
      <p v-if="data.days_since_first_post !== null">首条有效发布距今 {{ data.days_since_first_post }} 天</p>
      <div v-if="data.recent_claims.length" class="table-wrap">
        <table>
          <caption>最近的认领申请</caption>
          <thead><tr><th scope="col">物品</th><th scope="col">地点</th><th scope="col">进度</th><th scope="col">最近处理</th></tr></thead>
          <tbody><tr v-for="claim in data.recent_claims" :key="claim.claim_id">
            <th scope="row">{{ claim.title }}</th><td>{{ claim.location }}</td>
            <td><span class="status" :class="claim.status">{{ claimStatus[claim.status] }}</span></td>
            <td>{{ claim.last_event_at ? fullDate.format(new Date(claim.last_event_at)) : '—' }}
              <span v-if="claim.last_actor"> · {{ claim.last_actor }}</span></td>
          </tr></tbody>
        </table>
      </div>
      <p v-else>暂无认领申请</p>
    </template>
  </section>
</template>
