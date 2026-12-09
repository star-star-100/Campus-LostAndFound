<script setup>
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import { X } from '@lucide/vue'

const props = defineProps({
  open: Boolean,
  title: { type: String, default: '' },
  description: { type: String, default: '' },
  overlayMs: { type: Number, default: 180 },
  panelMs: { type: Number, default: 220 },
  closeMs: { type: Number, default: 150 },
  offset: { type: Number, default: 8 },
  scale: { type: Number, default: 0.98 },
  closeLabel: { type: String, default: '关闭弹窗' },
  className: { type: String, default: '' },
})
const emit = defineEmits(['close', 'closed'])
const panel = ref(null)
const rendered = ref(false)
const phase = ref('mounting')
const id = useId()
const titleId = `${id}-title`
const descriptionId = `${id}-description`
const closingProperties = new Set(['opacity', 'transform'])
const focusableSelector = 'a[href], button, input:not([type="hidden"]), select, textarea, [tabindex]'
const motionStyle = computed(() => ({
  '--modal-overlay-time': `${props.overlayMs}ms`,
  '--modal-panel-time': `${props.panelMs}ms`,
  '--modal-close-time': `${props.closeMs}ms`,
  '--modal-offset': `${props.offset}px`,
  '--modal-scale': props.scale,
}))
let opener = null

function releasePanel() {
  panel.value?.close()
  if (opener?.isConnected) opener.focus({ preventScroll: true })
  opener = null
}

function finishClose() {
  releasePanel()
  rendered.value = false
  emit('closed')
}

function finishIfStill() {
  if (props.open || phase.value !== 'closing') return
  const moving = panel.value?.getAnimations().some(animation =>
    closingProperties.has(animation.transitionProperty) &&
    animation.effect?.target === panel.value &&
    !animation.effect.pseudoElement &&
    animation.playState !== 'finished',
  )
  if (!moving) finishClose()
}

watch(() => props.open, async (open, _, onCleanup) => {
  if (open && panel.value?.open) {
    phase.value = 'open'
    return
  }
  if (!open && !rendered.value) return

  let current = true
  onCleanup(() => { current = false })
  if (open) {
    opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    phase.value = 'mounting'
    rendered.value = true
    await nextTick()
    if (!current || !panel.value) return

    const element = panel.value
    element.showModal()
    element.focus({ preventScroll: true })
    // Commit the start values before the open target is applied.
    void element.offsetWidth
    phase.value = 'open'
  } else if (!panel.value?.open || props.closeMs <= 1 || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    finishClose()
  } else {
    phase.value = 'closing'
    await nextTick()
    if (current) finishIfStill()
  }
}, { immediate: true })

function transitionFinished(event) {
  if (!event.pseudoElement && closingProperties.has(event.propertyName)) finishIfStill()
}

function closeFromBackdrop(event) {
  const box = event.currentTarget.getBoundingClientRect()
  if (event.clientX < box.left || event.clientX >= box.right ||
      event.clientY < box.top || event.clientY >= box.bottom) emit('close')
}

function trapTab(event) {
  const element = panel.value
  if (event.defaultPrevented || event.target.closest('dialog') !== element) return
  const focusable = Array.from(element.querySelectorAll(focusableSelector)).filter(node =>
    node.tabIndex >= 0 && !node.matches(':disabled') && node.getClientRects().length &&
    getComputedStyle(node).visibility === 'visible' && node.closest('dialog') === element,
  )
  const first = focusable[0]
  const last = focusable.at(-1)
  const focused = document.activeElement
  if (!first || !focusable.includes(focused) || focused === (event.shiftKey ? first : last)) {
    event.preventDefault()
    const target = event.shiftKey ? last : first
    target?.focus()
  }
}

onBeforeUnmount(releasePanel)
</script>

<template>
  <dialog v-if="rendered" ref="panel" class="sheet modal-entrance" :class="className"
    :data-phase="phase" :style="motionStyle" tabindex="-1" autofocus role="dialog" aria-modal="true"
    :aria-labelledby="title ? titleId : undefined" :aria-describedby="description ? descriptionId : undefined"
    @cancel.prevent="emit('close')" @click.self="closeFromBackdrop" @keydown.tab="trapTab"
    @transitionend.self="transitionFinished" @transitioncancel.self="transitionFinished">
    <header class="sheet-header">
      <div>
        <h2 v-if="title" :id="titleId">{{ title }}</h2>
        <p v-if="description" :id="descriptionId">{{ description }}</p>
      </div>
      <button class="icon-button" type="button" :aria-label="closeLabel" @click="emit('close')"><X :size="21" /></button>
    </header>
    <div class="sheet-body"><slot /></div>
  </dialog>
</template>

<style scoped>
.modal-entrance[open] {
  animation: none;
  opacity: 0;
  transform: translateY(var(--modal-offset)) scale(var(--modal-scale));
  transition: opacity var(--modal-panel-time) cubic-bezier(0.2, 0.8, 0.2, 1),
    transform var(--modal-panel-time) cubic-bezier(0.2, 0.8, 0.2, 1);
}
.modal-entrance::backdrop {
  position: absolute;
  inset: 0;
  background: rgba(7, 8, 10, 0.62);
  backdrop-filter: none;
  opacity: 0;
  transition: opacity var(--modal-overlay-time) linear;
}
.modal-entrance[open][data-phase='open'] {
  opacity: 1;
  transform: none;
}
.modal-entrance[data-phase='open']::backdrop {
  opacity: 1;
}
.modal-entrance[data-phase='closing'],
.modal-entrance[data-phase='closing']::backdrop {
  transition-duration: var(--modal-close-time);
}
.modal-entrance:focus-visible {
  outline: 2px solid var(--focus, #367dcc);
  outline-offset: 3px;
}
@media (prefers-reduced-motion: reduce) {
  .modal-entrance[open],
  .modal-entrance::backdrop {
    transition-duration: 0ms;
  }
}
</style>
