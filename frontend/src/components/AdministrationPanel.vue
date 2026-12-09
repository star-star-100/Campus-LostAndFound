<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '../api'
import { useCampus } from '../campus'
import SelectField from './SelectField.vue'

const { catalog, loadCatalog, tell, handleError } = useCampus()
const kind = ref('categories')
const entry = ref('')
const name = ref('')
const scope = ref('member')
const title = ref('')
const body = ref('')
const pendingMessage = ref(null)
const error = ref('')
const busy = ref(false)
const vocabularies = [{ value: 'categories', label: '分类' }, { value: 'locations', label: '地点' }, { value: 'departments', label: '部门' }]
const scopes = [{ value: 'member', label: '普通用户' }, { value: 'staff', label: '工作人员' },
  { value: 'admin', label: '管理员' }, { value: 'all', label: '全部活跃账号' }]
const entries = computed(() => [{ value: '', label: '新增条目' },
  ...(catalog.value[kind.value] || []).map(row => ({ value: row.id, label: row.name }))])
watch(kind, () => { entry.value = ''; name.value = '' })
watch(entry, id => { name.value = entries.value.find(row => row.value === id && id)?.label || '' })

async function execute(action) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}

function saveVocabulary() {
  return execute(async () => {
    const path = `/admin/vocabulary/${kind.value}${entry.value ? '/' + entry.value : ''}`
    await api(path, { method: entry.value ? 'PATCH' : 'POST', body: { name: name.value } })
    await loadCatalog()
    entry.value = ''
    name.value = ''
    tell('基础数据已保存')
  })
}

function sendMessage() {
  return execute(async () => {
    const payload = { scope: scope.value, title: title.value, body: body.value }
    const fingerprint = JSON.stringify(payload)
    if (pendingMessage.value?.fingerprint !== fingerprint) pendingMessage.value = { key: crypto.randomUUID(), fingerprint }
    const result = await api('/admin/broadcast', { method: 'POST', body: { ...payload, key: pendingMessage.value.key } })
    pendingMessage.value = null
    title.value = ''
    body.value = ''
    tell(`已发送给 ${result.delivered} 个账号`)
  })
}
</script>

<template>
  <div class="operations-panel">
    <p v-if="error" role="alert" class="form-error">{{ error }}</p>
    <form class="chart-card form-stack" @submit.prevent="saveVocabulary">
      <h2>分类、地点与部门</h2>
      <div class="form-grid">
        <SelectField v-model="kind" label="数据类别" :options="vocabularies" />
        <SelectField v-model="entry" label="选择条目" :options="entries" />
      </div>
      <label>名称<input v-model.trim="name" required minlength="2" maxlength="40"></label>
      <div class="form-actions"><button class="button primary" type="submit" :disabled="busy">保存条目</button></div>
    </form>
    <form class="chart-card form-stack" @submit.prevent="sendMessage">
      <h2>发送系统通知</h2>
      <SelectField v-model="scope" label="接收范围" :options="scopes" />
      <label>标题<input v-model.trim="title" required minlength="2" maxlength="100"></label>
      <label>内容<textarea v-model.trim="body" required minlength="2" maxlength="800" rows="3"></textarea></label>
      <div class="form-actions"><button class="button primary" type="submit" :disabled="busy">发送通知</button></div>
    </form>
  </div>
</template>
