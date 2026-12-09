<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { Clock3, PackageCheck, Plus, Search, X } from '@lucide/vue'
import { api, withPhoto } from '../api'
import { useCampus } from '../campus'
import { localInputDate } from '../ui'
import DateField from './DateField.vue'
import PhotoField from './PhotoField.vue'
import SelectField from './SelectField.vue'
import SubmitButton from './SubmitButton.vue'

const props = defineProps({ options: { type: Object, required: true } })
const { catalog, loadCatalog, refresh, show, close, handleError } = useCampus()
const existing = props.options.item
const hint = props.options.hint
const photo = ref(null)
const busy = ref(false)
const error = ref('')
const showTime = ref(Boolean(existing?.occurred_at))
const tried = ref(false)
const categoryField = ref(null)
const locationField = ref(null)
const timeInput = ref(null)
const submitButton = ref(null)
const today = localInputDate(Date.now()).slice(0, 10)
const [existingDate, existingTime] = existing?.occurred_at ? localInputDate(existing.occurred_at).split('T') : ['', '']
const categoryOptions = computed(() => catalog.value.categories.map(row => ({ value: row.id, label: row.name })))
const locationOptions = computed(() => catalog.value.locations.map(row => ({ value: row.id, label: row.name })))
const form = reactive({
  kind: existing?.kind || props.options.kind,
  title: existing?.title || hint?.title || '',
  description: existing?.description || '',
  category_id: existing?.category.id || hint?.category.id || '',
  location_id: existing?.location.id || catalog.value.locations.find(row => row.id === hint?.location.id)?.id || '',
  date: existing?.occurred_date || existingDate || today,
  time: existingTime,
})

onMounted(() => {
  if (!catalog.value.categories.length) loadCatalog().catch(failure => { error.value = failure.message })
})

async function addTime() {
  showTime.value = true
  await nextTick()
  timeInput.value?.focus()
}

function removeTime() {
  form.time = ''
  showTime.value = false
}

async function submit() {
  if (busy.value) return
  tried.value = true
  if (!form.category_id || !form.location_id) {
    error.value = form.category_id ? '请选择发生地点' : '请选择物品分类'
    if (form.category_id) locationField.value?.focus()
    else categoryField.value?.focus()
    return
  }
  busy.value = true
  const outcome = await submitButton.value.run(() => {
    const { date, time, ...fields } = form
    const occurred = time ? { occurred_at: new Date(`${date}T${time}`).toISOString() } : { occurred_date: date }
    return api(existing ? `/items/${existing.id}` : '/items', {
      method: existing ? 'PATCH' : 'POST', body: withPhoto({ ...fields, ...occurred }, photo.value),
    })
  })
  if (!outcome) return
  busy.value = false
  if (outcome.ok) {
    const result = outcome.value
    refresh(result.review_state === 'pending' ? '已提交发布审核' : existing ? '修改已保存' : '物品信息已发布')
    show('item', { id: result.id })
  } else {
    error.value = outcome.error.message
    handleError(outcome.error)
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
      <div class="form-field"><span class="field-label">物品分类</span>
        <SelectField ref="categoryField" v-model="form.category_id" label="物品分类" placeholder="请选择分类"
          :options="categoryOptions" required :invalid="tried && !form.category_id" />
      </div>
      <div class="form-field"><span class="field-label">发生地点</span>
        <SelectField ref="locationField" v-model="form.location_id" label="发生地点" placeholder="请选择地点"
          :current-label="existing && form.location_id === existing.location.id ? existing.location.name : ''"
          :options="locationOptions" required :invalid="tried && !form.location_id" />
      </div>
    </div>
    <div class="form-field">
      <span class="field-label">发生日期</span>
      <DateField v-model="form.date" label="发生日期" :max="today" />
      <button v-if="!showTime" class="time-action" type="button" @click="addTime"><Plus :size="15" />添加具体时间（选填）</button>
      <div v-else class="optional-time">
        <label><span>具体时间 <small>选填</small></span>
          <span class="time-input"><Clock3 :size="16" />
            <input ref="timeInput" v-model.trim="form.time" placeholder="例如 14:30" maxlength="5"
              pattern="(?:[01][0-9]|2[0-3]):[0-5][0-9]" title="请输入 24 小时制时间，例如 14:30" autocomplete="off">
          </span>
        </label>
        <button class="icon-button" type="button" aria-label="移除具体时间" @click="removeTime"><X :size="17" /></button>
      </div>
    </div>
    <label>公开描述<textarea v-model.trim="form.description" rows="4" required minlength="5" maxlength="1400"
      placeholder="填写可帮助辨认的特征和线索。身份证件号码等信息请勿公开。"></textarea></label>
    <PhotoField v-model="photo" :label="existing ? '替换照片（可选）' : '物品照片（可选）'" />
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="form-actions"><button type="button" class="button secondary" @click="close">取消</button>
      <SubmitButton ref="submitButton" :label="existing ? '保存修改' : '确认发布'" /></div>
  </form>
</template>
