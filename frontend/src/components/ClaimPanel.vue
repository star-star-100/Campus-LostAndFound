<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { CalendarDays, Check, ClipboardList, Info, PackageCheck, X } from '@lucide/vue'
import { api, withPhoto } from '../api'
import { useCampus } from '../campus'
import { claimStatus, fullDate } from '../ui'
import PhotoField from './PhotoField.vue'

const props = defineProps({ options: { type: Object, required: true } })
const { canReview, show, close, refresh, handleError } = useCampus()
const applying = props.options.type === 'apply'
const detail = ref(null)
const loading = ref(!applying)
const description = ref('')
const photo = ref(null)
const error = ref('')
const busy = ref(false)
const action = ref('')
const note = ref('')
const request = new AbortController()
const labels = {
  approve: '通过审核', reject: '驳回申请', handover: '登记已交还',
  complete: '我已收到物品', cancel: '取消申请',
}
const actionHelp = {
  approve: '通过后，该物品的其他待审核申请会关闭。',
  handover: '请完成现场交还后再登记。接下来由失主确认收回。',
  complete: '请核对已经收到这件物品。确认后，这条认领会结案，物品状态更新为已归还。',
  cancel: '取消后，这条申请会结束。',
}
const acceptsNote = computed(() => ['approve', 'reject', 'handover'].includes(action.value))
const actions = computed(() => {
  if (!detail.value) return []
  if (detail.value.owned) return { pending: ['cancel'], handed_over: ['complete'] }[detail.value.status] || []
  if (!canReview.value) return []
  return { pending: ['reject', 'approve'], approved: ['handover'] }[detail.value.status] || []
})

async function load() {
  try {
    detail.value = await api(`/claims/${props.options.id}`, { signal: request.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => { if (!applying) load() })
onUnmounted(() => request.abort())

async function submit() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (applying) {
      const claim = await api('/claims', {
        method: 'POST',
        body: withPhoto({ item_id: props.options.item.id, description: description.value }, photo.value),
      })
      refresh('已提交认领申请')
      show('claim', { id: claim.id })
    } else {
      const body = acceptsNote.value ? { note: note.value } : undefined
      await api(`/claims/${detail.value.id}/${action.value}`, { method: 'POST', body })
      refresh('认领状态已更新')
      action.value = ''
      note.value = ''
      await load()
    }
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form v-if="applying" class="form-stack" @submit.prevent="submit">
    <div class="info-box"><ClipboardList :size="21" /><div><strong>{{ options.item.title }}</strong><p>请描述照片中看不出的特征，帮助工作人员核对。</p></div></div>
    <label>认领说明<textarea v-model.trim="description" rows="5" required minlength="10" maxlength="1400"
      placeholder="例如遗失经过、特殊标记或物品内含物，至少 10 个字符。"></textarea></label>
    <PhotoField v-model="photo" label="认领证明（可选，仅审核人员和你可见）" />
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="form-actions"><button class="button secondary" type="button" @click="close">取消</button>
      <button class="button primary" type="submit" :disabled="busy">{{ busy ? '正在提交…' : '提交申请' }}</button></div>
  </form>
  <p v-else-if="loading" role="status">正在加载认领…</p>
  <div v-else-if="detail" class="detail-layout">
    <div class="detail-title"><span class="status" :class="detail.status">{{ claimStatus[detail.status] }}</span><h3>{{ detail.title }}</h3></div>
    <div class="detail-facts"><span>申请人 · {{ detail.applicant }}</span><span><CalendarDays :size="17" />{{ fullDate.format(new Date(detail.created_at)) }}</span></div>
    <div class="detail-description"><h4>认领说明</h4><p>{{ detail.description }}</p></div>
    <div v-if="detail.photo" class="detail-description"><h4>认领证明</h4><img class="evidence-photo" :src="detail.photo" alt="申请人提交的证明照片"></div>
    <div v-if="detail.history.length" class="detail-description">
      <h4>处理记录</h4>
      <ol class="timeline"><li v-for="(entry, index) in detail.history" :key="index">
        <strong>{{ claimStatus[entry.status] }}</strong> <span>{{ entry.actor }} · {{ fullDate.format(new Date(entry.created_at)) }}</span>
        <p v-if="entry.note">{{ entry.note }}</p>
      </li></ol>
    </div>
    <form v-if="action" class="form-stack confirm-box" @submit.prevent="submit">
      <div v-if="actionHelp[action]" class="info-box">
        <Info :size="18" /><span>{{ actionHelp[action] }}</span>
      </div>
      <label v-if="acceptsNote">处理备注<textarea v-model.trim="note" rows="3" maxlength="300" :required="action === 'reject'"
        :placeholder="action === 'reject' ? '请说明驳回原因' : '可记录交接地点等信息'"></textarea></label>
      <div class="form-actions"><button class="button secondary" type="button" @click="action = ''; note = ''">返回</button>
        <button class="button" :class="['cancel', 'reject'].includes(action) ? 'danger' : 'primary'" type="submit" :disabled="busy">{{ labels[action] }}</button></div>
    </form>
    <div v-else-if="actions.length" class="form-actions">
      <button v-for="choice in actions" :key="choice" class="button" :class="['cancel', 'reject'].includes(choice) ? 'secondary' : 'primary'" type="button" @click="action = choice">
        <component :is="['cancel', 'reject'].includes(choice) ? X : ['handover', 'complete'].includes(choice) ? PackageCheck : Check" :size="16" />{{ labels[choice] }}
      </button>
    </div>
  </div>
  <p v-if="!applying && error" class="form-error" role="alert">{{ error }}</p>
</template>
