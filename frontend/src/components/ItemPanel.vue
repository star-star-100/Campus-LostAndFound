<script setup>
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { Bookmark, CalendarDays, MapPin, Maximize2, PackageCheck, Pencil, Tag, Trash2, X } from '@lucide/vue'
import { api } from '../api'
import { useCampus } from '../campus'
import { formatOccurrence, itemLabel, kindLabel } from '../ui'
import ItemPhoto from './ItemPhoto.vue'

const props = defineProps({ id: { type: Number, required: true } })
const { user, requireUser, show, close, refresh, tell, handleError } = useCampus()
const item = shallowRef(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const remove = ref(false)
const saved = ref(false)
const media = shallowRef({ status: 'loading' })
const viewer = ref(false)
const viewerBox = ref(null)
const viewerButton = ref(null)
const active = computed(() => item.value?.disposition === 'active' && item.value.status !== 'withdrawn')
const canFavorite = computed(() => active.value && item.value.review_state === 'approved')
const canEdit = computed(() => active.value && item.value.owned && item.value.status === 'open')
const compactMedia = computed(() => ['empty', 'error'].includes(media.value.status))
const photoSource = computed(() => media.value.source)
// 按照片比例分配媒体区宽度：横图给得多，竖图收窄。
const mediaShare = computed(() => {
  const ratio = media.value.ratio
  if (!ratio) return '52%'
  return ratio >= 1.4 ? '58%' : ratio < .95 ? '42%' : '50%'
})

watch(() => props.id, async (id, _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  try {
    item.value = await api(`/items/${id}`, { signal: request.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}, { immediate: true })

watch([() => props.id, () => user.value?.id], async ([id, account], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  saved.value = false
  if (!account) return
  try {
    saved.value = (await api(`/items/${id}/favorite`, { signal: request.signal })).saved
  } catch (failure) {
    if (failure.name !== 'AbortError') handleError(failure)
  }
}, { immediate: true })

async function openViewer() {
  viewer.value = true
  await nextTick()
  viewerBox.value?.showModal()
}

function closeViewer() {
  viewerBox.value?.close()
  viewer.value = false
  viewerButton.value?.focus({ preventScroll: true })
}

function viewerImageFailed() {
  closeViewer()
  tell('图片加载失败，请稍后重试。')
}

async function toggleFavorite() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await api(`/items/${props.id}/favorite`, { method: saved.value ? 'DELETE' : 'PUT' })
    saved.value = !saved.value
    refresh(saved.value ? '已收藏物品' : '已取消收藏')
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}

async function withdraw() {
  busy.value = true
  error.value = ''
  try {
    await api(`/items/${props.id}`, { method: 'DELETE' })
    refresh('物品已撤回')
    close()
  } catch (failure) {
    error.value = failure.message
    handleError(failure)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <p v-if="loading" class="detail-state" role="status">正在加载物品…</p>
  <article v-else-if="item" class="detail-layout" :style="{ '--media-share': mediaShare }"
    :class="{ 'detail-plain': compactMedia }">
    <div class="detail-summary">
      <h3 class="detail-name">{{ item.title }}</h3>
      <div class="detail-tags">
        <span class="kind-pill" :class="item.kind">{{ kindLabel[item.kind] }}</span>
        <span class="status" :class="item.status">{{ itemLabel(item) }}</span>
      </div>
      <dl class="detail-facts">
        <div><dt><MapPin :size="15" aria-hidden="true" />地点</dt><dd>{{ item.location.name }}</dd></div>
        <div class="detail-date"><dt><CalendarDays :size="15" aria-hidden="true" />发生日期</dt><dd>{{ formatOccurrence(item) }}</dd></div>
        <div class="detail-category"><dt><Tag :size="15" aria-hidden="true" />分类</dt><dd>{{ item.category.name }}</dd></div>
      </dl>
      <button v-if="photoSource" ref="viewerButton" type="button" class="text-button detail-expand" @click="openViewer">
        <Maximize2 :size="15" />查看完整图片
      </button>
    </div>
    <ItemPhoto class="detail-media" :item="item" @media="media = $event" />
    <div class="detail-body">
      <div class="detail-description">
        <h4>物品描述</h4>
        <p>{{ item.description }}</p>
      </div>
      <div class="detail-publisher">
        <span class="avatar" aria-hidden="true">{{ item.publisher.slice(0, 1) }}</span>
        <div><strong>{{ item.publisher }}</strong><small>发布者</small></div>
      </div>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    </div>
    <footer v-if="remove || canFavorite || canEdit" class="detail-footer">
      <div v-if="remove" class="confirm-box">
        <p>撤回后，物品将从大厅隐藏，待审核认领也会结束。确认撤回这条发布？</p>
        <div class="form-actions">
          <button type="button" class="button secondary" :disabled="busy" @click="remove = false">返回</button>
          <button type="button" class="button danger" :disabled="busy" @click="withdraw">确认撤回</button>
        </div>
      </div>
      <div v-else class="form-actions">
        <button v-if="canFavorite" type="button" class="button secondary detail-favorite"
          :aria-pressed="saved" :disabled="busy" @click="requireUser(toggleFavorite)">
          <Bookmark :size="16" />{{ saved ? '取消收藏' : '收藏' }}
        </button>
        <template v-if="canEdit">
          <button type="button" class="button secondary" @click="remove = true"><Trash2 :size="16" />撤回发布</button>
          <button type="button" class="button primary" @click="show('publish', { item })"><Pencil :size="16" />编辑发布</button>
        </template>
        <button v-else-if="item.status === 'open' && item.review_state === 'approved' && item.kind === 'found'"
          type="button" class="button primary" @click="requireUser(() => show('apply', { item }))">
          <PackageCheck :size="17" />申请认领
        </button>
        <button v-else-if="item.status === 'open' && item.review_state === 'approved'"
          type="button" class="button primary" @click="requireUser(() => show('publish', { kind: 'found', hint: item }))">
          <PackageCheck :size="17" />登记对应拾获
        </button>
      </div>
    </footer>
  </article>
  <p v-else-if="error" class="detail-state" role="alert">{{ error }}</p>

  <Teleport to="body">
    <dialog v-if="viewer && photoSource" ref="viewerBox" class="image-viewer"
      :aria-label="`${item.title} 完整图片`" @cancel.prevent="closeViewer">
      <button type="button" class="image-viewer-close" aria-label="关闭完整图片" autofocus @click="closeViewer"><X :size="22" /></button>
      <img :src="photoSource" :alt="item.title" @error="viewerImageFailed">
      <p class="image-viewer-caption">{{ item.title }}</p>
    </dialog>
  </Teleport>
</template>
