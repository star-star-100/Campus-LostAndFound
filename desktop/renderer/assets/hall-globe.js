// Adapted from Magic UI's MIT-licensed Globe at 2ef6969696aa8ddea19dbaf9a77536285e318694.
import createGlobe from './hall-cobe.js'

const movementDamping = 1400
const globeConfig = {
  devicePixelRatio: 2,
  phi: 0,
  theta: 0.3,
  dark: 0,
  diffuse: 0.4,
  mapSamples: 16000,
  mapBrightness: 1.2,
  baseColor: [1, 1, 1],
  markerColor: [0.23, 0.23, 0.23],
  glowColor: [1, 1, 1],
  markers: [
    { location: [14.5995, 120.9842], size: 0.03 },
    { location: [19.076, 72.8777], size: 0.1 },
    { location: [23.8103, 90.4125], size: 0.05 },
    { location: [30.0444, 31.2357], size: 0.07 },
    { location: [39.9042, 116.4074], size: 0.08 },
    { location: [-23.5505, -46.6333], size: 0.1 },
    { location: [19.4326, -99.1332], size: 0.1 },
    { location: [40.7128, -74.006], size: 0.1 },
    { location: [34.6937, 135.5022], size: 0.05 },
    { location: [41.0082, 28.9784], size: 0.06 },
  ],
}

function mountGlobe(canvas) {
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const listeners = new AbortController()
  const options = { signal: listeners.signal }
  let pointer = null
  let phi = globeConfig.phi
  let offset = 0
  let targetOffset = 0
  let velocity = 0
  let lastFrame = performance.now()

  const initialWidth = canvas.offsetWidth * globeConfig.devicePixelRatio
  let globe
  try {
    globe = createGlobe(canvas, {
      ...globeConfig,
      width: initialWidth,
      height: initialWidth,
      onRender(state) {
        const now = performance.now()
        const step = Math.min((now - lastFrame) / 1000, 1 / 60)
        lastFrame = now
        if (!pointer && !motion.matches) phi += 0.005
        if (motion.matches) {
          offset = targetOffset
          velocity = 0
        } else {
          // Magic UI uses a spring with mass 1, stiffness 100 and damping 30.
          velocity += (100 * (targetOffset - offset) - 30 * velocity) * step
          offset += velocity * step
        }
        state.phi = phi + offset
        state.width = canvas.width
        state.height = canvas.height
      },
    })
  } catch {
    canvas.closest('.globe').classList.add('globe-static')
    return
  }

  const size = new ResizeObserver(() => globe.resize())
  size.observe(canvas)
  canvas.classList.add('is-ready')
  canvas.addEventListener('pointerdown', event => {
    if (pointer || event.button !== 0) return
    pointer = { id: event.pointerId, start: event.clientX }
    canvas.setPointerCapture(event.pointerId)
    canvas.classList.add('is-dragging')
  }, options)
  canvas.addEventListener('pointermove', event => {
    if (pointer?.id === event.pointerId) targetOffset += (event.clientX - pointer.start) / movementDamping
  }, options)
  const endDrag = event => {
    if (pointer?.id !== event.pointerId) return
    pointer = null
    canvas.classList.remove('is-dragging')
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    canvas.addEventListener(type, endDrag, options)
  }

  return () => {
    listeners.abort()
    size.disconnect()
    globe.destroy()
  }
}

export function createHallGlobe({ h, onMounted, onUnmounted, ref }) {
  return {
    name: 'HallGlobe',
    setup() {
      const canvas = ref(null)
      let dispose
      onMounted(() => { dispose = mountGlobe(canvas.value) })
      onUnmounted(() => dispose?.())
      return () => h('div', { class: 'globe', 'aria-hidden': 'true' }, [
        h('canvas', { ref: canvas, class: 'globe-canvas' }),
      ])
    },
  }
}
