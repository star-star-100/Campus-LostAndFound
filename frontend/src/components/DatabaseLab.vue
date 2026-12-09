<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '../api'
import { useCampus } from '../campus'
import SelectField from './SelectField.vue'
import DateField from './DateField.vue'
import DatabaseExperiments from './DatabaseExperiments.vue'

const { user, handleError } = useCampus()
const section = ref('experiments')
const choices = [
  { value: 'experiments', label: '动手实验' }, { value: 'queries', label: '查业务数据' },
  { value: 'procedures', label: '工作台报表' }, { value: 'functions', label: '核对统计' },
]
const procedure = ref('GetDashboardStats')
const allowed = [{ value: 'GetDashboardStats', label: '工作台统计' }, { value: 'GetUserActivityReport', label: '账号活动' }]
const query = ref('join')
const presets = [{ value: 'join', label: '认领与物品关联' }, { value: 'nested', label: '超期且无未结案认领' },
  { value: 'aggregate', label: '按日发布与归还统计' }]
const userId = ref(user.value?.id || 1)
const days = ref(30)
const parameterDate = ref('')
const objects = ref([])
const privileges = ref([])
const results = ref([])
const executed = ref(false)
const error = ref('')
const busy = ref(false)
const fields = computed(() => Object.keys(results.value[0] || {}))
const fieldLabels = {
  claim_id: '认领编号', title: '物品', location: '地点', status: '状态', last_actor: '最近处理人',
  created_at: '记录时间', id: '编号', disposition: '处置状态', day: '日期', published: '发布数', returned: '已归还',
  lost: '正在寻找', found: '招领中', approval_rate: '认领通过率', lost_count: '寻物发布', found_count: '招领发布',
  claim_count: '认领申请', completed_count: '已完成认领', days_since_first_post: '首条发布距今天数', name: '统计项', value: '结果',
}

watch(section, () => {
  results.value = []
  executed.value = false
  error.value = ''
})

async function run() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  const pane = section.value
  try {
    let response
    if (pane === 'procedures') response = await api(`/admin/db/procedures/${procedure.value}/execute`, {
      method: 'POST', body: { user_id: procedure.value === 'GetUserActivityReport' ? userId.value : null },
    })
    else if (pane === 'functions') response = await api(`/admin/db/functions/sample/value?user_id=${userId.value}${parameterDate.value ? '&registered=' + encodeURIComponent(parameterDate.value) : ''}`)
    else response = await api(`/admin/queries/${query.value}?days=${days.value}`)
    if (section.value !== pane) return
    results.value = response.results
    executed.value = true
  } catch (failure) {
    if (failure.name !== 'AbortError' && section.value === pane) {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    busy.value = false
  }
}

async function showDefinitions(event) {
  if (!event.target.open || objects.value.length) return
  try {
    objects.value = (await api('/admin/db/triggers')).results
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  }
}

async function showPrivileges(event) {
  if (!event.target.open || privileges.value.length) return
  try {
    privileges.value = (await api('/admin/db/privileges')).results
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  }
}
</script>

<template>
  <div class="operations-panel">
    <div class="segmented management-tabs" aria-label="数据库实验类别">
      <button v-for="choice in choices" :key="choice.value" type="button" :aria-pressed="section === choice.value"
        :class="{ active: section === choice.value }" @click="section = choice.value">{{ choice.label }}</button>
    </div>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <DatabaseExperiments v-if="section === 'experiments'" />
    <form v-if="['procedures', 'functions', 'queries'].includes(section)" class="chart-card form-stack" @submit.prevent="run">
      <SelectField v-if="section === 'procedures'" v-model="procedure" label="选择报表" :options="allowed" />
      <SelectField v-if="section === 'queries'" v-model="query" label="预设查询" :options="presets" />
      <label v-if="section === 'functions' || section === 'procedures' && procedure === 'GetUserActivityReport'">用户编号<input
        v-model.number="userId" type="number" min="1" required></label>
      <DateField v-if="section === 'functions'" v-model="parameterDate" label="登记日期（选填）" />
      <label v-if="section === 'queries' && query !== 'join'">天数<input v-model.number="days" type="number" min="1" max="3650" required></label>
      <div class="form-actions"><button class="button primary" type="submit" :disabled="busy">{{ busy ? '正在查询…' : '查询' }}</button></div>
    </form>
    <p v-if="executed && !results.length" class="empty-state compact">暂无符合条件的数据</p>
    <div v-else-if="results.length" class="table-wrap">
      <table>
        <caption>业务库查询结果</caption><thead><tr><th v-for="field in fields" :key="field" scope="col">{{ fieldLabels[field] ?? field }}</th></tr></thead>
        <tbody><tr v-for="(row, index) in results" :key="index"><td v-for="field in fields" :key="field">{{ row[field] ?? '—' }}</td></tr></tbody>
      </table>
    </div>
    <details class="query-definition chart-card" @toggle="showDefinitions">
      <summary>查看各触发器的 MySQL 定义</summary>
      <details v-for="object in objects" :key="object.name" class="query-definition">
        <summary>{{ object.description }}</summary>
        <pre>{{ object.definition }}</pre>
      </details>
    </details>
    <details class="query-definition chart-card" @toggle="showPrivileges">
      <summary>查看部署账号的权限范围</summary>
      <ul><li v-for="role in privileges" :key="role.name"><strong>{{ role.name }}</strong> {{ role.description }}</li></ul>
    </details>
  </div>
</template>
