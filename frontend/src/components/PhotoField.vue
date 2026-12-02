<script setup>
import { onUnmounted, ref } from 'vue'
import { ImagePlus, X } from '@lucide/vue'

defineProps({ label: { type: String, required: true } })
const model = defineModel({ default: null })
const input = ref(null)
const preview = ref('')
const error = ref('')

function choose() {
  if (preview.value) URL.revokeObjectURL(preview.value)
  const file = input.value.files[0]
  error.value = file?.size > 3 * 1024 * 1024 ? '图片大小不能超过 3 MB，请重新选择。' : ''
  model.value = error.value ? null : file || null
  preview.value = model.value ? URL.createObjectURL(model.value) : ''
}

function remove() {
  input.value.value = ''
  choose()
}

onUnmounted(() => { if (preview.value) URL.revokeObjectURL(preview.value) })
</script>

<template>
  <div class="photo-field">
    <label class="upload-button">
      <img v-if="preview" :src="preview" alt="图片预览"><ImagePlus v-else :size="23" />
      <span>{{ model?.name || label }}<small>JPG、PNG 或 WebP，最大 3 MB</small></span>
      <input ref="input" type="file" accept="image/jpeg,image/png,image/webp" :aria-label="label" @change="choose">
    </label>
    <button v-if="model || error" class="icon-button" type="button" aria-label="移除照片" @click="remove"><X :size="18" /></button>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  </div>
</template>
