<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import { useCampus } from '../campus'
import { claimStatus, itemStatus } from '../ui'

const { handleError } = useCampus()
const selected = ref('match')
const sameCategory = ref(true)
const days = ref(60)
const result = ref(null)
const error = ref('')
const busy = ref(false)
let request

const examples = {
  match: { title: '匹配与通知', action: '运行匹配实验', help: '小林丢了蓝牙耳机，小周在同一地点拾到无线耳机。切换招领分类，比较匹配结果和通知数量。' },
  claim: { title: '认领与归还', action: '运行交接流程', help: '用一只蓝色保温杯跑完申请、审核、登记交还和本人确认。' },
  retention: { title: '超期处置', action: '运行超期筛选', help: '两件物品都保管了 65 天，其中一件有人认领。改变保管期限，查看哪件进入待处置。' },
}
const example = computed(() => examples[selected.value])
const columnValues = {
  认领状态: claimStatus,
  物品状态: itemStatus,
  最终处置状态: { active: '继续保管', pending_disposal: '待处置' },
}

watch([selected, sameCategory, days], () => { result.value = null; error.value = '' })
onUnmounted(() => request?.abort())

async function run() {
  if (busy.value) return
  busy.value = true
  result.value = null
  error.value = ''
  request = new AbortController()
  try {
    const body = selected.value === 'match' ? { same_category: sameCategory.value }
      : selected.value === 'retention' ? { retention_days: days.value } : {}
    result.value = await api(`/admin/db/experiments/${selected.value}`, {
      method: 'POST', body, signal: request.signal,
    })
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    busy.value = false
  }
}

function format(column, value) {
  return columnValues[column]?.[value] ?? (value || value === 0 ? value : '—')
}
</script>

<template>
  <div class="operations-panel">
    <div class="segmented management-tabs" aria-label="选择实验">
      <button v-for="(option, key) in examples" :key="key" type="button"
        :class="{ active: selected === key }" :aria-pressed="selected === key" :disabled="busy"
        @click="selected = key">{{ option.title }}</button>
    </div>
    <form class="chart-card form-stack" @submit.prevent="run">
      <p>{{ example.help }}</p>
      <div v-if="selected === 'match'" class="segmented management-tabs" aria-label="招领分类">
        <button type="button" :class="{ active: sameCategory }" :aria-pressed="sameCategory" :disabled="busy"
          @click="sameCategory = true">同属电子设备</button>
        <button type="button" :class="{ active: !sameCategory }" :aria-pressed="!sameCategory" :disabled="busy"
          @click="sameCategory = false">招领改为随身物品</button>
      </div>
      <label v-if="selected === 'retention'">保管期限（天）
        <input v-model.number="days" type="number" min="1" max="3650" :disabled="busy" required>
      </label>
      <div class="button-row">
        <button type="submit" class="button primary" :disabled="busy">{{ busy ? '运行中…' : example.action }}</button>
        <span class="experiment-note">使用隔离的样例数据</span>
      </div>
    </form>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div v-if="result" class="operations-panel" aria-label="实验结果">
      <p role="status" class="experiment-note">{{ result.engine === 'mysql' ? 'MySQL 实验库' : 'SQLite 临时实验库' }}运行结果</p>
      <div v-for="table in result.tables" :key="table.title" class="table-wrap">
        <table>
          <caption>{{ table.title }}</caption>
          <thead><tr><th v-for="column in table.columns" :key="column" scope="col">{{ column }}</th></tr></thead>
          <tbody>
            <tr v-for="(row, index) in table.rows" :key="index">
              <td v-for="(value, cell) in row" :key="cell">{{ format(table.columns[cell], value) }}</td>
            </tr>
            <tr v-if="!table.rows.length"><td :colspan="table.columns.length">没有生成记录</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
