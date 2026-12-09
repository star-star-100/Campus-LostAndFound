<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const SHRINK_MS = 300
const LOADING_MS = 760
const SPIN_MS = 900
const CHECK_MS = 280
const BOUNCE_MS = 440
const SUCCESS_MS = 850
const ERROR_MS = 900

const props = defineProps({
  label: { type: String, required: true },
  shrinkMs: { type: Number, default: SHRINK_MS },
  checkMs: { type: Number, default: CHECK_MS },
  bounceMs: { type: Number, default: BOUNCE_MS },
  successMs: { type: Number, default: SUCCESS_MS },
  breathe: { type: Boolean, default: true },
})

const button = ref(null)
const phase = ref('idle')
const loadingElapsed = ref(false)
const reducedMotion = ref(false)
const pressedWithHover = ref(false)
let activeRun

const motionStyle = computed(() => ({
  '--shrink-time': `${props.shrinkMs}ms`,
  '--spin-time': `${SPIN_MS}ms`,
  '--draw-time': `${props.checkMs}ms`,
  '--bounce-time': `${props.bounceMs}ms`,
}))
const announcement = computed(() => ({
  loading: '正在提交',
  success: '提交成功',
  error: '提交失败',
}[phase.value] || ''))

function showOutcome() {
  if (loadingElapsed.value && activeRun.outcome) {
    phase.value = activeRun.outcome.ok ? 'success' : 'error'
  }
}

async function collectOutcome(run, request) {
  try {
    run.outcome = { ok: true, value: await request() }
  } catch (error) {
    run.outcome = { ok: false, error }
  }
  if (activeRun === run) showOutcome()
}

function run(request) {
  if (phase.value !== 'idle') return
  reducedMotion.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  pressedWithHover.value = button.value.matches(':hover')
  loadingElapsed.value = reducedMotion.value
  phase.value = reducedMotion.value ? 'loading' : 'shrinking'
  return new Promise(resolve => {
    activeRun = { resolve, outcome: null }
    void collectOutcome(activeRun, request)
  })
}

function finish() {
  const { resolve, outcome } = activeRun
  activeRun = null
  phase.value = 'idle'
  resolve(outcome)
}

watch(phase, (current, _, onCleanup) => {
  let advance = finish
  let duration
  switch (current) {
    case 'shrinking':
      duration = props.shrinkMs
      advance = () => { phase.value = 'loading' }
      break
    case 'loading':
      if (reducedMotion.value) return
      duration = LOADING_MS
      advance = () => {
        loadingElapsed.value = true
        showOutcome()
      }
      break
    case 'success':
      duration = props.successMs + (reducedMotion.value ? 0 : Math.max(props.checkMs, props.bounceMs))
      break
    case 'error':
      duration = ERROR_MS + (reducedMotion.value ? 0 : props.checkMs)
      break
    default:
      return
  }
  const timer = setTimeout(advance, duration)
  onCleanup(() => clearTimeout(timer))
})

onBeforeUnmount(() => {
  activeRun?.resolve()
  activeRun = null
})

defineExpose({ run })
</script>

<template>
  <span class="submit-control">
    <button ref="button" type="submit" class="submit-button" :data-phase="phase"
      :data-reduced="reducedMotion" :data-pressed-hover="pressedWithHover" :style="motionStyle"
      :aria-label="label" :aria-busy="phase === 'loading'">
      <span class="submit-surface" aria-hidden="true">
        <span v-if="phase === 'idle' || phase === 'shrinking' || (phase === 'loading' && reducedMotion)"
          class="submit-layer submit-label">{{ label }}</span>
        <span v-else-if="phase === 'loading' && !reducedMotion" class="submit-layer">
          <span class="submit-ring" :class="{ breathing: breathe, 'is-paused': loadingElapsed }">
            <svg width="26" height="26" viewBox="0 0 26 26" fill="none" class="spinning">
              <circle cx="13" cy="13" r="11" stroke="rgba(237, 238, 240, 0.18)" stroke-width="2" />
              <circle cx="13" cy="13" r="11" stroke="currentColor" stroke-width="2" stroke-dasharray="3.2 7" />
            </svg>
          </span>
        </span>
        <span v-else-if="phase === 'success' || phase === 'error'" class="submit-layer">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
            <path v-if="phase === 'success'" d="M5 12.5 9.5 17 19 7" pathLength="1" />
            <path v-else d="M6 6 18 18 M18 6 6 18" pathLength="1" />
          </svg>
        </span>
      </span>
    </button>
    <span class="submit-announcement" role="status" aria-live="polite">{{ announcement }}</span>
  </span>
</template>

<style scoped>
.submit-control {
  position: relative;
  display: inline-flex;
  flex: none;
}
.submit-button {
  position: relative;
  width: 236px;
  height: 54px;
  padding: 0 18px;
  border: 0;
  border-radius: 16px;
  background: transparent;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.01em;
}
.submit-button:focus-visible {
  outline: 2px solid #c9f45a;
  outline-offset: 3px;
}
.submit-surface,
.submit-layer {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  pointer-events: none;
}
.submit-surface {
  border: 1px solid rgba(237, 238, 240, 0.16);
  border-radius: inherit;
  background-color: var(--primary, #155ba6);
  color: #edeef0;
}
.submit-button[data-phase='idle']:hover .submit-surface,
.submit-button[data-pressed-hover='true']:is([data-phase='shrinking'], [data-phase='loading']) .submit-surface {
  border-color: rgba(237, 238, 240, 0.32);
}
.submit-label {
  padding-inline: 17px;
}
[data-phase='shrinking'] .submit-label {
  animation: submit-shrink var(--shrink-time) ease-in-out both;
}
.submit-ring {
  display: inline-flex;
}
.spinning {
  animation: submit-spin var(--spin-time) linear infinite;
}
.breathing {
  animation: submit-breathe var(--spin-time) ease-in-out infinite;
}
.submit-ring.is-paused,
.submit-ring.is-paused .spinning {
  animation-play-state: paused;
}
[data-phase='success'] .submit-surface {
  background-color: rgba(74, 222, 128, 0.16);
  border-color: rgba(74, 222, 128, 0.55);
  color: #4ade80;
  box-shadow: 0 0 0 4px rgba(74, 222, 128, 0.08);
}
[data-phase='error'] .submit-surface {
  background-color: rgba(248, 113, 113, 0.12);
  border-color: rgba(248, 113, 113, 0.45);
  color: #f87171;
}
[data-reduced='false']:is([data-phase='success'], [data-phase='error']) .submit-surface {
  transition: background-color var(--draw-time), border-color var(--draw-time), color var(--draw-time);
}
[data-reduced='false'][data-phase='success'] .submit-surface {
  animation: submit-bounce var(--bounce-time) ease-in-out;
}
[data-reduced='false'] path {
  stroke-dasharray: 1;
  animation: submit-draw var(--draw-time) linear both;
}
.submit-announcement {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
@keyframes submit-shrink {
  to { opacity: 0; transform: scale(0.82); }
}
@keyframes submit-spin {
  to { transform: rotate(360deg); }
}
@keyframes submit-breathe {
  50% { opacity: 0.62; transform: scale(1.055); }
}
@keyframes submit-bounce {
  50% { transform: scale(1.05); }
}
@keyframes submit-draw {
  from { stroke-dashoffset: 1; }
  to { stroke-dashoffset: 0; }
}
</style>
