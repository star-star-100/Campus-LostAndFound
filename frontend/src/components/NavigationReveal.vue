<script setup>
import { nextTick, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const props = defineProps({
  enabled: { type: Boolean, default: true },
  target: { type: HTMLElement, default: null },
  duration: { type: Number, default: 430 },
  fromClick: { type: Boolean, default: true },
})
const router = useRouter()
const route = useRoute()
const EDGE_WIDTH = 56
const RADIUS_OVERSCAN = 64
const root = document.documentElement
let active
let sequence = 0

function resetStyle(target, previousName, previousPriority) {
  delete root.dataset.campusNavReveal
  root.style.removeProperty('--campus-reveal-x')
  root.style.removeProperty('--campus-reveal-y')
  root.style.removeProperty('--campus-reveal-edge')
  if (previousName) target.style.setProperty('view-transition-name', previousName, previousPriority)
  else target.style.removeProperty('view-transition-name')
}

function cancelReveal() {
  sequence += 1
  if (!active) return
  active.transition.skipTransition()
  active.animation?.cancel()
  active.reset()
  active = null
}

function reveal(event, to) {
  if (!props.enabled || event.defaultPrevented || event.button !== 0 ||
      event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
      event.currentTarget.target.toLowerCase() === '_blank') return
  if (!active && router.resolve(to).fullPath === route.fullPath) return

  cancelReveal()
  const target = props.target
  if (!target?.isConnected || window.matchMedia('(prefers-reduced-motion: reduce)').matches ||
      typeof document.startViewTransition !== 'function' ||
      typeof window.CSS?.registerProperty !== 'function' ||
      typeof root.animate !== 'function') return

  event.preventDefault()
  const token = sequence
  const width = root.clientWidth
  const height = root.clientHeight
  const linkBox = event.currentTarget.getBoundingClientRect()
  const x = props.fromClick ? (event.detail > 0 ? event.clientX : linkBox.left + linkBox.width / 2) : width / 2
  const y = props.fromClick ? (event.detail > 0 ? event.clientY : linkBox.top + linkBox.height / 2) : height / 2
  const radius = Math.hypot(Math.max(x, width - x), Math.max(y, height - y))
  const duration = Math.max(200, Math.min(700, props.duration))
  const name = target.style.getPropertyValue('view-transition-name')
  const priority = target.style.getPropertyPriority('view-transition-name')
  const reset = () => resetStyle(target, name, priority)

  root.dataset.campusNavReveal = ''
  root.style.setProperty('--campus-reveal-edge', `${EDGE_WIDTH}px`)
  target.style.setProperty('view-transition-name', 'campus-nav-workspace')

  async function updateRoute() {
    if (token !== sequence) return
    const failure = await router.push(to)
    if (failure && token === sequence) active?.transition.skipTransition()
    await nextTick()
  }

  let transition
  try {
    transition = document.startViewTransition(updateRoute)
  } catch {
    reset()
    void updateRoute().catch(() => {})
    return
  }
  const run = { transition, animation: null, reset }
  active = run
  void transition.updateCallbackDone.catch(() => transition.skipTransition())
  void transition.ready.then(() => {
    if (active !== run) return
    if (!target.isConnected) {
      transition.skipTransition()
      return
    }
    const box = target.getBoundingClientRect()
    root.style.setProperty('--campus-reveal-x', `${x - box.left}px`)
    root.style.setProperty('--campus-reveal-y', `${y - box.top}px`)
    // Both snapshot edges share one animated radius.
    run.animation = root.animate(
      { '--campus-reveal-radius': ['0px', `${radius + RADIUS_OVERSCAN + EDGE_WIDTH}px`] },
      { pseudoElement: '::view-transition', duration, easing: 'ease-out', fill: 'both' },
    )
  }).catch(() => transition.skipTransition())

  function finish() {
    if (active !== run) return
    run.animation?.cancel()
    reset()
    active = null
  }
  void transition.finished.then(finish, finish)
}

onBeforeUnmount(cancelReveal)
</script>

<template>
  <slot :reveal="reveal" />
</template>

<style>
@property --campus-reveal-radius {
  syntax: '<length>';
  inherits: true;
  initial-value: 0px;
}
html[data-campus-nav-reveal] {
  view-transition-name: none;
  --campus-reveal-x: 0px;
  --campus-reveal-y: 0px;
}
html[data-campus-nav-reveal]::view-transition {
  pointer-events: none;
}
html[data-campus-nav-reveal]::view-transition-group(campus-nav-workspace),
html[data-campus-nav-reveal]::view-transition-old(campus-nav-workspace),
html[data-campus-nav-reveal]::view-transition-new(campus-nav-workspace) {
  animation: none;
  mix-blend-mode: normal;
}
html[data-campus-nav-reveal]::view-transition-image-pair(campus-nav-workspace) {
  --edge-start: max(0px, calc(var(--campus-reveal-radius) - var(--campus-reveal-edge)));
  min-height: calc(100dvh - var(--window-bar-height, 0px));
  background: radial-gradient(
    circle at var(--campus-reveal-x) var(--campus-reveal-y),
    transparent 0 var(--edge-start),
    var(--primary, #155ba6) var(--edge-start),
    #438fe1 max(0px, calc(var(--campus-reveal-radius) - 14px)),
    #a5d3ff var(--campus-reveal-radius),
    transparent var(--campus-reveal-radius)
  );
}
html[data-campus-nav-reveal]::view-transition-old(campus-nav-workspace) {
  mask-image: radial-gradient(
    circle at var(--campus-reveal-x) var(--campus-reveal-y),
    transparent max(0px, calc(var(--campus-reveal-radius) - 1px)),
    #000 var(--campus-reveal-radius)
  );
}
html[data-campus-nav-reveal]::view-transition-new(campus-nav-workspace) {
  clip-path: circle(var(--edge-start) at var(--campus-reveal-x) var(--campus-reveal-y));
}
</style>
