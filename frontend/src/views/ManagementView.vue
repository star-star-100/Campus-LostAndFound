<script setup>
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { Archive, ArrowRight, ChartNoAxesColumnIncreasing, ChevronLeft, ChevronRight, ClipboardCheck, Database, Download, ListChecks, RefreshCw, Settings, Users } from '@lucide/vue'
import { api } from '../api'
import { useCampus } from '../campus'
import SelectField from '../components/SelectField.vue'
import UserActivityReport from '../components/UserActivityReport.vue'
import { claimStatus, fullDate, identities, roles } from '../ui'

const ItemWorkflowPanel = defineAsyncComponent(() => import('../components/ItemWorkflowPanel.vue'))
const AdministrationPanel = defineAsyncComponent(() => import('../components/AdministrationPanel.vue'))
const DatabaseLab = defineAsyncComponent(() => import('../components/DatabaseLab.vue'))
const DashboardTrend = defineAsyncComponent(() => import('../components/DashboardTrend.vue'))
const { show, user, catalog, change, refresh, handleError } = useCampus()
const tab = ref('dashboard')
const status = ref('pending')
const statusOptions = [{ value: '', label: '全部状态' }, ...Object.entries(claimStatus).map(([value, label]) => ({ value, label }))]
const data = ref(null)
const error = ref('')
const busy = ref(true)
const working = ref(null)
const retry = ref(0)
const cursors = ref([])
const exporting = ref(false)
const reportAccount = ref(null)
const editing = ref(null)
const affiliation = ref({ role: 'member', identity: 'student', department_id: '' })
const special = computed(() => ['review', 'disposition', 'setup', 'database'].includes(tab.value))
const departmentOptions = computed(() => [{ value: '', label: '未分配' },
  ...(catalog.value.departments || []).map(row => ({ value: row.id, label: row.name }))])
const roleOptions = [{ value: 'member', label: roles.member }, { value: 'staff', label: roles.staff }]
const identityOptions = Object.entries(identities).map(([value, label]) => ({ value, label }))
let reportTrigger
const pageSize = 40
const tabs = computed(() => [
  { id: 'dashboard', label: '业务概览', icon: ChartNoAxesColumnIncreasing },
  { id: 'claims', label: '认领审核', icon: ClipboardCheck },
  { id: 'review', label: '发布审核', icon: ClipboardCheck },
  { id: 'disposition', label: '超期处置', icon: Archive },
  ...(user.value?.role === 'admin' ? [
    { id: 'users', label: '用户管理', icon: Users },
    { id: 'audit', label: '操作日志', icon: ListChecks },
    { id: 'setup', label: '基础管理', icon: Settings },
    { id: 'database', label: '数据库实验', icon: Database },
  ] : []),
])
const metrics = [
  { label: '待审核', key: 'pending' },
  { label: '待交接', key: 'approved' },
  { label: '待确认收回', key: 'handed_over' },
  { label: '已完成', key: 'completed' },
]
const charts = computed(() => [
  { title: '各分类发布数量', rows: data.value?.categories || [] },
  { title: '各地点发布数量', rows: data.value?.locations || [] },
].map(chart => ({ ...chart, maximum: Math.max(1, ...chart.rows.map(row => row.count)) })))
const rows = computed(() => data.value?.results || [])
const actions = {
  login_succeeded: '登录成功', login_failed: '登录失败', user_enabled: '启用账号', user_disabled: '停用账号',
  user_affiliation: '更新角色与部门', vocabulary_created: '新增基础数据', vocabulary_renamed: '修改基础数据',
  broadcast_notification: '发送系统通知', database_report: '执行数据库报表',
  database_experiment: '运行数据库实验',
}
const csvColumns = {
  claims: ['物品', '申请人', '提交时间', '进度'],
  users: ['姓名', '用户名', '角色', '状态'],
  audit: ['操作人', '操作', '目标账号', '来源 IP', '时间'],
}

function pagePath(view, filter, before, limit = pageSize) {
  if (view === 'dashboard') return view
  const query = new URLSearchParams({ limit })
  if (view === 'claims' && filter) query.set('status', filter)
  if (before) query.set('before', before)
  return `${view}?${query}`
}

watch([tab, status], () => { cursors.value = [] }, { flush: 'sync' })
watch(tab, () => { reportAccount.value = null; editing.value = null })
const endpoint = computed(() => special.value ? null : pagePath(tab.value, status.value, cursors.value.at(-1)))

watch([endpoint, change, retry], async ([path], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  busy.value = Boolean(path)
  error.value = ''
  data.value = null
  if (!path) return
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

function openReport(account, target) {
  reportTrigger = target
  reportAccount.value = account
}

function closeReport() {
  reportAccount.value = null
  reportTrigger?.focus()
}

function openAffiliation(row) {
  editing.value = row
  reportAccount.value = null
  affiliation.value = { role: row.role, identity: row.identity, department_id: row.department_id || '' }
}

async function saveAffiliation() {
  working.value = editing.value.id
  error.value = ''
  try {
    const body = { ...affiliation.value, department_id: affiliation.value.department_id || null }
    await api(`/admin/users/${editing.value.id}/affiliation`, { method: 'PATCH', body })
    editing.value = null
    refresh('账号角色与部门已保存')
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    working.value = null
  }
}

function csvCell(value) {
  const text = String(value ?? '')
  const safe = /^[\s]*[=+\-@]|^[\t\r]/.test(text) ? "'" + text : text
  return '"' + safe.replaceAll('"', '""') + '"'
}

async function downloadRecords() {
  exporting.value = true
  error.value = ''
  const view = tab.value
  const filter = status.value
  const csv = [csvColumns[view]]
  let cursor
  try {
    do {
      const page = await api('/admin/' + pagePath(view, filter, cursor, 100))
      for (const row of page.results) {
        if (view === 'claims') csv.push([row.title, row.applicant, row.created_at, claimStatus[row.status]])
        else if (view === 'users') csv.push([row.name, row.username, roles[row.role], row.active ? '启用' : '停用'])
        else csv.push([row.actor, actions[row.action], row.detail, row.ip, row.created_at])
      }
      cursor = page.next_cursor
    } while (cursor)
    const url = URL.createObjectURL(new Blob(['\uFEFF', csv.map(row => row.map(csvCell).join(',')).join('\r\n')], {
      type: 'text/csv;charset=utf-8',
    }))
    const link = document.createElement('a')
    link.href = url
    link.download = `校园失物招领-${tabs.value.find(entry => entry.id === view)?.label || view}.csv`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <section class="subpage">
    <div class="section-heading"><div><h1>工作人员工作台</h1><p>审核认领、登记交还并查看失主确认进度。</p></div>
      <div v-if="!special" class="board-tools">
        <button v-if="tab !== 'dashboard'" type="button" class="button secondary" :disabled="exporting || busy" @click="downloadRecords"><Download :size="17" />导出 CSV</button>
        <button type="button" class="button secondary" aria-label="刷新工作台" @click="retry++"><RefreshCw :size="17" />刷新</button>
      </div>
    </div>
    <div class="segmented management-tabs" aria-label="工作台模块">
      <button v-for="option in tabs" :key="option.id" :class="{ active: tab === option.id }" :aria-pressed="tab === option.id" type="button" @click="tab = option.id">
        <component :is="option.icon" :size="17" />{{ option.label }}
      </button>
    </div>
    <SelectField v-if="tab === 'claims'" v-model="status" class="management-filter" label="认领状态" :options="statusOptions" />
    <ItemWorkflowPanel v-if="tab === 'review' || tab === 'disposition'" :stage="tab" />
    <AdministrationPanel v-else-if="tab === 'setup'" />
    <DatabaseLab v-else-if="tab === 'database'" />
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div v-if="busy" class="empty-state compact" role="status">正在加载…</div>
    <div v-else-if="data && tab === 'dashboard'" class="dashboard">
      <div class="summary-grid">
        <button v-for="metric in metrics" :key="metric.key" class="summary-tile metric-link" type="button" @click="status = metric.key; tab = 'claims'">
          <span class="summary-icon"><ClipboardCheck :size="23" /></span><div><strong>{{ data.claims[metric.key] || 0 }}</strong><span>{{ metric.label }}</span></div><ArrowRight :size="17" />
        </button>
      </div>
      <div class="summary-tile"><div><strong>{{ data.approval_rate == null ? '—' : data.approval_rate + '%' }}</strong><span>已审核认领通过率</span></div></div>
      <div class="summary-tile"><div><strong>{{ data.return_rate == null ? '—' : data.return_rate + '%' }}</strong><span>招领归还率</span></div></div>
      <div v-for="chart in charts" :key="chart.title" class="chart-card"><h2>{{ chart.title }}</h2>
        <div v-for="row in chart.rows" :key="row.name" class="chart-row">
          <span>{{ row.name }}</span><div class="bar-track"><div :style="{ width: (row.count / chart.maximum * 100) + '%' }"></div></div><strong>{{ row.count }}</strong>
        </div>
      </div>
      <DashboardTrend v-if="data.trend?.length" :rows="data.trend" />
    </div>
    <div v-else-if="data && !rows.length" class="empty-state compact"><span class="empty-icon"><ClipboardCheck :size="25" /></span><h3>暂无符合条件的记录</h3></div>
    <div v-else-if="data" class="table-wrap">
      <table v-if="tab === 'claims'">
        <thead><tr><th>物品</th><th>申请人</th><th>提交时间</th><th>进度</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in rows" :key="row.id"><th scope="row">{{ row.title }}</th><td>{{ row.applicant }}</td><td>{{ fullDate.format(new Date(row.created_at)) }}</td>
          <td><span class="status" :class="row.status">{{ claimStatus[row.status] }}</span></td><td><button class="text-button" type="button" @click="show('claim', { id: row.id })">查看<ArrowRight :size="15" /></button></td></tr></tbody>
      </table>
      <table v-else-if="tab === 'users'">
        <thead><tr><th>姓名</th><th>用户名</th><th>角色</th><th>状态</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in rows" :key="row.id"><th scope="row">{{ row.name }}</th><td>{{ row.username }}</td><td>{{ roles[row.role] }}<span v-if="row.role === 'member'"> · {{ identities[row.identity] }}</span></td>
          <td><span class="status" :class="row.active ? 'approved' : 'withdrawn'">{{ row.active ? '启用' : '停用' }}</span></td>
          <td><div class="user-actions">
            <button v-if="row.role !== 'admin'" class="text-button" type="button" :disabled="working !== null" @click="switchUser(row)">{{ row.active ? '停用' : '启用' }}</button>
            <button class="text-button" type="button" :aria-label="`查看 ${row.name} 的活动`" @click="openReport(row, $event.currentTarget)">活动</button>
            <button v-if="row.role !== 'admin'" class="text-button" type="button" @click="openAffiliation(row)">角色与部门</button>
          </div></td></tr></tbody>
      </table>
      <table v-else>
        <thead><tr><th>操作人</th><th>操作</th><th>目标账号</th><th>来源 IP</th><th>时间</th></tr></thead>
        <tbody><tr v-for="row in rows" :key="row.id"><th scope="row">{{ row.actor || '—' }}</th><td>{{ actions[row.action] || row.action }}</td>
          <td>{{ row.detail }}</td><td>{{ row.ip || '—' }}</td><td>{{ fullDate.format(new Date(row.created_at)) }}</td></tr></tbody>
      </table>
    </div>
    <UserActivityReport v-if="tab === 'users' && reportAccount" :key="reportAccount.id" :account="reportAccount"
      @close="closeReport" @error="handleError" />
    <form v-if="tab === 'users' && editing" class="chart-card form-stack" @submit.prevent="saveAffiliation">
      <h2>{{ editing.name }}的角色与部门</h2>
      <div class="form-grid">
        <SelectField v-model="affiliation.role" label="应用角色" :options="roleOptions" />
        <SelectField v-model="affiliation.identity" label="校园身份" :options="identityOptions" />
        <SelectField v-model="affiliation.department_id" label="部门" :options="departmentOptions" />
      </div>
      <div class="form-actions">
        <button class="button secondary" type="button" :disabled="working !== null" @click="editing = null">取消</button>
        <button class="button primary" type="submit" :disabled="working !== null">保存</button>
      </div>
    </form>
    <div v-if="tab !== 'dashboard' && (cursors.length || data?.next_cursor)" class="pagination">
      <span>第 {{ cursors.length + 1 }} 页</span>
      <div>
        <button class="icon-button" type="button" aria-label="上一页" :disabled="busy || !cursors.length" @click="cursors.pop()"><ChevronLeft :size="18" /></button>
        <button class="icon-button" type="button" aria-label="下一页" :disabled="busy || !data?.next_cursor" @click="cursors.push(data.next_cursor)"><ChevronRight :size="18" /></button>
      </div>
    </div>
  </section>
</template>
