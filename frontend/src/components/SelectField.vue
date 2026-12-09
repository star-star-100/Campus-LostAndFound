<script setup>
import { computed, nextTick, ref } from 'vue'
import { Check, ChevronDown } from '@lucide/vue'
import { useFieldPopover } from '../useFieldPopover'

const props = defineProps({
  label: { type: String, required: true },
  options: { type: Array, required: true },
  placeholder: { type: String, default: '请选择' },
  currentLabel: { type: String, default: '' },
  required: Boolean,
  invalid: Boolean,
})
const model = defineModel({ type: [String, Number], default: '' })
const { popupId, trigger, panel, open, onBeforeToggle, show, close } = useFieldPopover()
const active = ref(-1)
const selected = computed(() => props.options.findIndex(option => option.value === model.value))
const text = computed(() => props.options[selected.value]?.label || props.currentLabel || props.placeholder)

function optionId(index) {
  return `${popupId}-option-${index}`
}

function setActive(index) {
  if (!props.options.length) return
  active.value = Math.max(0, Math.min(index, props.options.length - 1))
  nextTick(() => document.getElementById(optionId(active.value))?.scrollIntoView({ block: 'nearest' }))
}

function onToggle(event) {
  onBeforeToggle(event)
  if (open.value) setActive(Math.max(selected.value, 0))
}

function choose(index) {
  if (props.options[index]) model.value = props.options[index].value
  close(true)
}

function keydown(event) {
  const key = event.key
  if (key === 'ArrowDown' || key === 'ArrowUp') {
    event.preventDefault()
    if (open.value) setActive(active.value + (key === 'ArrowDown' ? 1 : -1))
    else {
      show()
      if (selected.value < 0 && key === 'ArrowUp') setActive(props.options.length - 1)
    }
  } else if (open.value && ['Enter', ' ', 'Home', 'End', 'Escape'].includes(key)) {
    event.preventDefault()
    event.stopPropagation()
    if (key === 'Escape') close(true)
    else if (key === 'Home' || key === 'End') setActive(key === 'Home' ? 0 : props.options.length - 1)
    else choose(active.value)
  } else if (open.value && key === 'Tab') {
    close()
  }
}

defineExpose({ focus: () => trigger.value?.focus() })
</script>

<template>
  <div class="field-control select-field">
    <button ref="trigger" type="button" class="field-trigger" role="combobox" :aria-label="label"
      aria-haspopup="listbox" :aria-controls="popupId" :aria-expanded="open" :aria-required="required || undefined"
      :aria-invalid="invalid || undefined" :aria-activedescendant="open && active >= 0 ? optionId(active) : undefined"
      :popovertarget="popupId" @keydown="keydown">
      <slot name="leading" />
      <span class="field-value" :class="{ placeholder: selected < 0 && !currentLabel }">{{ text }}</span>
      <ChevronDown class="field-chevron" :size="15" />
    </button>
    <div :id="popupId" ref="panel" class="field-popup select-popup" popover="auto" role="listbox" :aria-label="label" @beforetoggle="onToggle">
      <div v-for="(option, index) in options" :id="optionId(index)" :key="option.value" class="select-option"
        :class="{ active: index === active }" role="option" :aria-selected="index === selected"
        @mousedown.prevent @pointermove="active = index" @click="choose(index)">
        <span>{{ option.label }}</span><Check v-if="index === selected" :size="16" />
      </div>
    </div>
  </div>
</template>
