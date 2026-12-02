<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight, ChartNoAxesColumnIncreasing, ChevronDown, ClipboardCheck, RefreshCw, Users } from '@lucide/vue'
import { api } from '../api'
import { useCampus } from '../campus'
import { claimStatus, fullDate, roles } from '../ui'

const { show, user, change, refresh, handleError } = useCampus()
const tab = ref('dashboard')
const status = ref('pending')
const data = ref(null)
const error = ref('')
const busy = ref(true)
const working = ref(null)
const retry = ref(0)
const tabs = computed(() => [
  { id: 'dashboard', label: '业务概览', icon: ChartNoAxesColumnIncreasing },
  { id: 'claims', label: '认领审核', icon: ClipboardCheck },
  ...(user.value?.role === 'admin' ? [{ id: 'users', label: '用户管理', icon: Users }] : []),
])
const metrics = [
  { label: '待审核', key: 'pending', tone: 'pending' },
  { label: '待交接', key: 'approved', tone: 'approved' },
  { label: '待确认收回', key: 'handed_over', tone: 'handed_over' },
  { label: '已完成', key: 'completed', tone: 'completed' },
]
const countMax = computed(() => Math.max(1, ...(data.value?.categories || []).map(category => category.count)))
const endpoint = computed(() => tab.value === 'claims' && status.value ? `claims?status=${status.value}` : tab.value)

watch([endpoint, change, retry], async ([path], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  busy.value = true
  error.value = ''
  data.value = null
  try {
    data.value = await api('/admin/' + path, { signal: request.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    if (!request.signal.aborted) busy.value = false
  }
}, { immediate: true })

async function switchUser(account) {
  working.value = account.id
  error.value = ''
  try {
    await api(`/admin/users/${account.id}`, { method: 'PATCH', body: { active: !account.active } })
    refresh(account.active ? '账号已停用' : '账号已启用')
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    working.value = null
  }
}
</script>

<template>
  <section class="subpage">
    <div class="section-heading"><div><h1>工作人员工作台</h1><p>审核认领、登记交还并查看失主确认进度。</p></div>
      <button type="button" class="button secondary" aria-label="刷新工作台" @click="retry++"><RefreshCw :size="17" />刷新</button>
    </div>
    <div class="segmented management-tabs" aria-label="工作台模块">
      <button v-for="option in tabs" :key="option.id" :class="{ active: tab === option.id }" :aria-pressed="tab === option.id" type="button" @click="tab = option.id">
        <component :is="option.icon" :size="17" />{{ option.label }}
      </button>
    </div>
    <label v-if="tab === 'claims'" class="select-wrap management-filter">
      <select v-model="status" aria-label="认领状态">
        <option value="">全部状态</option><option v-for="(label, key) in claimStatus" :key="key" :value="key">{{ label }}</option>
      </select><ChevronDown :size="15" />
    </label>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div v-if="busy" class="empty-state compact" role="status">正在加载…</div>
    <div v-else-if="data && tab === 'dashboard'" class="dashboard">
      <div class="summary-grid">
        <button v-for="metric in metrics" :key="metric.key" class="summary-tile metric-link" type="button" @click="status = metric.key; tab = 'claims'">
          <span class="summary-icon" :class="metric.tone"><ClipboardCheck :size="23" /></span><div><strong>{{ data.claims[metric.key] || 0 }}</strong><span>{{ metric.label }}</span></div><ArrowRight :size="17" />
        </button>
      </div>
      <div class="chart-card"><h2>各分类发布数量</h2>
        <div v-for="category in data.categories" :key="category.name" class="chart-row">
          <span>{{ category.name }}</span><div class="bar-track"><div :style="{ width: (category.count / countMax * 100) + '%' }"></div></div><strong>{{ category.count }}</strong>
        </div>
      </div>
    </div>
    <div v-else-if="data && !data.length" class="empty-state compact"><span class="empty-icon"><ClipboardCheck :size="25" /></span><h3>暂无符合条件的记录</h3></div>
    <div v-else-if="data" class="table-wrap">
      <table v-if="tab === 'claims'">
        <thead><tr><th>物品</th><th>申请人</th><th>提交时间</th><th>进度</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in data" :key="row.id"><th scope="row">{{ row.title }}</th><td>{{ row.applicant }}</td><td>{{ fullDate.format(new Date(row.created_at)) }}</td>
          <td><span class="status" :class="row.status">{{ claimStatus[row.status] }}</span></td><td><button class="text-button" type="button" @click="show('claim', { id: row.id })">查看<ArrowRight :size="15" /></button></td></tr></tbody>
      </table>
      <table v-else>
        <thead><tr><th>姓名</th><th>用户名</th><th>角色</th><th>状态</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in data" :key="row.id"><th scope="row">{{ row.name }}</th><td>{{ row.username }}</td><td>{{ roles[row.role] }}</td>
          <td><span class="status" :class="row.active ? 'approved' : 'withdrawn'">{{ row.active ? '启用' : '停用' }}</span></td>
          <td><button v-if="row.role !== 'admin'" class="text-button" type="button" :disabled="working !== null" @click="switchUser(row)">{{ row.active ? '停用' : '启用' }}</button><span v-else>—</span></td></tr></tbody>
      </table>
    </div>
  </section>
</template>
