import { onBeforeUnmount, ref, useId } from 'vue'

export function useFieldPopover({ minWidth = 150, preferredHeight = 308, matchTrigger = true } = {}) {
  const popupId = useId()
  const trigger = ref(null)
  const panel = ref(null)
  const open = ref(false)

  function place(event) {
    if (!trigger.value || !panel.value || (event?.type === 'scroll' && event.target === panel.value)) return
    const rect = trigger.value.getBoundingClientRect()
    const viewport = document.documentElement
    const margin = 10
    const gap = 6
    const topEdge = document.querySelector('.window-bar')?.getBoundingClientRect().bottom ?? 0
    const below = viewport.clientHeight - rect.bottom - gap - margin
    const above = rect.top - topEdge - gap - margin
    const flip = below < preferredHeight && above > below
    const width = Math.min(matchTrigger ? Math.max(rect.width, minWidth) : minWidth, viewport.clientWidth - margin * 2)
    const left = Math.max(margin, Math.min(rect.left, viewport.clientWidth - width - margin))
    Object.assign(panel.value.style, {
      left: `${left}px`, width: `${width}px`, maxHeight: `${Math.min(preferredHeight, Math.max(below, above, 0))}px`,
      top: flip ? 'auto' : `${rect.bottom + gap}px`,
      bottom: flip ? `${viewport.clientHeight - rect.top + gap}px` : 'auto',
    })
  }

  function removeListeners() {
    window.removeEventListener('resize', place)
    document.removeEventListener('scroll', place, true)
    trigger.value?.closest('dialog')?.removeEventListener('animationend', place)
  }

  function onBeforeToggle(event) {
    open.value = event.newState === 'open'
    if (open.value) {
      place()
      window.addEventListener('resize', place)
      document.addEventListener('scroll', place, true)
      trigger.value?.closest('dialog')?.addEventListener('animationend', place)
    } else {
      removeListeners()
    }
  }

  function show() {
    if (!open.value) panel.value?.showPopover()
  }

  function close(focusTrigger = false) {
    if (open.value) panel.value?.hidePopover()
    if (focusTrigger) trigger.value?.focus({ preventScroll: true })
  }

  onBeforeUnmount(removeListeners)
  return { popupId, trigger, panel, open, onBeforeToggle, show, close }
}
