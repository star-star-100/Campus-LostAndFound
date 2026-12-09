<script setup>
import { ref, watch } from 'vue'
import { api } from '../api'
import { useCampus } from '../campus'

const props = defineProps({ stage: { type: String, required: true } })
const { show, refresh, handleError } = useCampus()
const rows = ref([])
const selected = ref(null)
const action = ref('')
const note = ref('')
const error = ref('')
const busy = ref(false)
const loading = ref(true)
const cursor = ref(null)
const next = ref(null)
const actions = {
  review: [['approve', '通过发布'], ['reject', '驳回发布']],
  disposition: [['retain', '继续保管'], ['archive', '归档'], ['dispose', '登记处置'], ['donate', '登记捐赠']],
}
const labels = Object.fromEntries(Object.values(actions).flat())

async function load(before = null) {
  loading.value = true
  error.value = ''
  const stage = props.stage
  try {
    const data = await api(`/admin/items?stage=${stage}${before ? '&before=' + before : ''}`)
    if (props.stage !== stage) return
    rows.value = data.results
    cursor.value = before
    next.value = data.next_cursor
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    if (props.stage === stage) loading.value = false
  }
}

watch(() => props.stage, () => { selected.value = null; load() }, { immediate: true })

function choose(row, key) {
  selected.value = row
  action.value = key
  note.value = ''
}

async function decide() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await api(`/admin/items/${selected.value.id}/${action.value}`, { method: 'POST', body: { note: note.value.trim() } })
    refresh(labels[action.value] + '成功')
    selected.value = null
    await load()
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="operations-panel">
    <p v-if="error" role="alert" class="form-error">{{ error }}</p>
    <p v-if="loading" role="status">正在加载记录…</p>
    <div v-else-if="rows.length" class="table-wrap">
      <table>
        <thead><tr><th>物品</th><th>发布者</th><th>地点</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in rows" :key="row.id">
          <th scope="row"><button type="button" class="text-button" @click="show('item', { id: row.id })">{{ row.title }}</button></th>
          <td>{{ row.publisher }}</td><td>{{ row.location.name }}</td>
          <td><div class="user-actions"><button v-for="[key, label] in actions[stage]" :key="key" type="button"
            class="text-button" :disabled="row.owned || busy" @click="choose(row, key)">{{ label }}</button></div></td>
        </tr></tbody>
      </table>
    </div>
    <p v-else class="empty-state compact">{{ stage === 'review' ? '暂无待审核发布' : '暂无待处置物品' }}</p>
    <div v-if="!loading && (cursor || next)" class="button-row">
      <button v-if="cursor" type="button" class="button secondary" @click="load()">返回首页</button>
      <button v-if="next" type="button" class="button secondary" @click="load(next)">下一页</button>
    </div>
    <form v-if="selected" class="chart-card form-stack" @submit.prevent="decide">
      <h2>{{ labels[action] }} · {{ selected.title }}</h2>
      <label>处理说明<textarea v-model="note" maxlength="300" rows="3" :required="['reject', 'dispose', 'donate'].includes(action)"></textarea></label>
      <div class="form-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="selected = null">取消</button>
        <button type="submit" class="button primary" :disabled="busy">确认</button>
      </div>
    </form>
  </div>
</template>
