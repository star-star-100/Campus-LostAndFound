<script setup>
import { computed, ref, watch } from 'vue'
import { ImageOff, PackageOpen } from '@lucide/vue'

const props = defineProps({ item: { type: Object, required: true } })
const failed = ref(false)
const source = computed(() => props.item.photo || (Number.isInteger(props.item.sample_photo) ? `/photos/item-${props.item.sample_photo}.webp` : null))
watch(source, () => { failed.value = false })
</script>

<template>
  <div class="item-image" :class="'tone-' + item.kind">
    <img v-if="source && !failed" :src="source" :alt="item.title" @error="failed = true">
    <span v-else class="photo-placeholder"><component :is="failed ? ImageOff : PackageOpen" :size="34" :stroke-width="1.45" />无图片</span>
  </div>
</template>
