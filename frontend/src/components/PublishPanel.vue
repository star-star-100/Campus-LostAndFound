<script setup>
import { onMounted, reactive, ref } from 'vue'
import { PackageCheck, Search } from '@lucide/vue'
import { api, withPhoto } from '../api'
import { useCampus } from '../campus'
import { localInputDate } from '../ui'
import PhotoField from './PhotoField.vue'

const props = defineProps({ options: { type: Object, required: true } })
const { catalog, loadCatalog, refresh, show, close, handleError } = useCampus()
const existing = props.options.item
const hint = props.options.hint
const photo = ref(null)
const busy = ref(false)
const error = ref('')
const form = reactive({
  kind: existing?.kind || props.options.kind,
  title: existing?.title || hint?.title || '',
  description: existing?.description || '',
  category_id: existing?.category.id || hint?.category.id || '',
  location_id: existing?.location.id || hint?.location.id || '',
  occurred_at: localInputDate(existing?.occurred_at || Date.now()),
})

onMounted(() => {
  if (!catalog.value.categories.length) loadCatalog().catch(failure => { error.value = failure.message })
})

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const payload = { ...form, occurred_at: new Date(form.occurred_at).toISOString() }
    const result = await api(existing ? `/items/${existing.id}` : '/items', {
      method: existing ? 'PATCH' : 'POST', body: withPhoto(payload, photo.value),
    })
    refresh(existing ? '修改已保存' : '物品信息已发布')
    show('item', { id: result.id })
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="form-stack" @submit.prevent="submit">
    <div v-if="!existing" class="type-picker">
      <label :class="{ active: form.kind === 'lost' }"><input v-model="form.kind" type="radio" name="kind" value="lost"><Search :size="19" />我丢失了物品</label>
      <label :class="{ active: form.kind === 'found' }"><input v-model="form.kind" type="radio" name="kind" value="found"><PackageCheck :size="19" />我捡到了物品</label>
    </div>
    <label>物品名称<input v-model.trim="form.title" required minlength="2" maxlength="100" placeholder="例如：白色无线耳机"></label>
    <div class="form-columns">
      <label>物品分类<select v-model.number="form.category_id" required><option value="" disabled>请选择</option>
        <option v-for="row in catalog.categories" :key="row.id" :value="row.id">{{ row.name }}</option></select></label>
      <label>发生地点<select v-model.number="form.location_id" required><option value="" disabled>请选择</option>
        <option v-for="row in catalog.locations" :key="row.id" :value="row.id">{{ row.name }}</option></select></label>
    </div>
    <label>发生时间<input v-model="form.occurred_at" type="datetime-local" required :max="localInputDate(Date.now() + 600000)"></label>
    <label>公开描述<textarea v-model.trim="form.description" rows="4" required minlength="5" maxlength="1400"
      placeholder="填写可帮助辨认的特征和线索。身份证件号码等信息请勿公开。"></textarea></label>
    <PhotoField v-model="photo" :label="existing ? '替换照片（可选）' : '物品照片（可选）'" />
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="form-actions"><button type="button" class="button secondary" @click="close">取消</button>
      <button type="submit" class="button primary" :disabled="busy">{{ busy ? '正在保存…' : existing ? '保存修改' : '确认发布' }}</button></div>
  </form>
</template>
