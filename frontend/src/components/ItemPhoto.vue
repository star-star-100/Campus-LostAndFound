<script setup>
import { computed, ref, watch } from 'vue'
import { ImageOff, PackageOpen } from '@lucide/vue'
import { useCampus } from '../campus'

const props = defineProps({ item: { type: Object, required: true }, thumbnail: Boolean })
const emit = defineEmits(['media'])
const { demo } = useCampus()
const failed = ref(false)
const ratio = ref(0)
const source = computed(() => (props.thumbnail && props.item.thumbnail) || props.item.photo || props.item.thumbnail ||
  (demo.value && Number.isInteger(props.item.sample_photo) ? `/photos/item-${props.item.sample_photo}.webp` : null))
// 细长或需要完整核对的图片改用适配容器，其余照片填满可用区域。
const adapt = computed(() => Boolean(props.item.document_example) || (ratio.value > 0 && (ratio.value < .78 || ratio.value > 2.1)))
watch(source, value => {
  failed.value = false
  ratio.value = 0
  emit('media', { status: value ? 'loading' : 'empty' })
}, { immediate: true })

function measure(event) {
  const image = event.target
  ratio.value = image.naturalHeight ? image.naturalWidth / image.naturalHeight : 0
  emit('media', { status: 'ready', source: source.value, ratio: ratio.value })
}

function fail() {
  failed.value = true
  emit('media', { status: 'error' })
}
</script>

<template>
  <div class="item-image" :class="{ 'image-adapt': adapt, 'image-empty': !source || failed }">
    <img v-if="source && !failed" :key="source" :src="source" :alt="item.title" :loading="thumbnail ? 'lazy' : 'eager'"
      decoding="async" @load="measure" @error="fail">
    <span v-else class="photo-placeholder">
      <component :is="failed ? ImageOff : PackageOpen" :size="30" :stroke-width="1.45" />
      {{ failed ? '图片加载失败' : '无图片' }}
    </span>
  </div>
</template>
