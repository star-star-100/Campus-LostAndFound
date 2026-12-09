<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

const canvas = ref(null)
const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
const mapWidth = 360
const mapHeight = 116

const paths = [
  [[-12, 89], [72, 89], [107, 54], [178, 54], [206, 82], [236, 82], [260, 58], [312, 58], [374, -4]],
  [[107, 54], [107, 23], [140, 23], [169, -6]],
  [[178, 54], [211, 21], [292, 21], [326, -13]],
  [[206, 82], [206, 107], [185, 128]],
  [[260, 58], [282, 80], [309, 80], [371, 111]],
]
const buildings = [
  [24, 49, 40, 22], [120, 66, 35, 17], [120, 92, 51, 15],
  [171, 13, 26, 18], [217, 34, 26, 28], [267, 28, 33, 19], [272, 91, 43, 14],
]
const nodes = [[72, 89], [107, 54], [178, 54], [206, 82], [260, 58], [312, 58], [292, 21]]

function measureRoute(points) {
  const segments = points.slice(1).map((end, index) => {
    const start = points[index]
    const length = Math.hypot(end[0] - start[0], end[1] - start[1])
    return { start, end, length }
  })
  return { segments, length: segments.reduce((sum, segment) => sum + segment.length, 0) }
}

const mainRoute = measureRoute(paths[0])
const upperRoute = measureRoute(paths[2])
const lowerRoute = measureRoute(paths[4])
const signals = [
  { route: mainRoute, offset: .16, duration: 11, size: 2.7 },
  { route: mainRoute, offset: .62, duration: 11, size: 1.6 },
  { route: upperRoute, offset: .5, duration: 8, size: 1.9 },
  { route: lowerRoute, offset: .31, duration: 8, size: 1.6 },
]

let context
let width = 0
let height = 0
let frame = 0
let lastPaint = 0
let phase = 0
let visible = false
let sizeObserver
let visibilityObserver

function routePoint(route, fraction) {
  let distance = fraction * route.length
  for (const { start, end, length } of route.segments) {
    if (distance <= length) {
      const position = distance / length
      return [start[0] + (end[0] - start[0]) * position, start[1] + (end[1] - start[1]) * position]
    }
    distance -= length
  }
  return route.segments.at(-1).end
}

function draw(seconds) {
  if (!context || !width || !height) return
  const xScale = width / mapWidth
  const yScale = height / mapHeight

  function dot(x, y, radius, color) {
    context.fillStyle = color
    context.beginPath()
    context.arc(x * xScale, y * yScale, radius, 0, Math.PI * 2)
    context.fill()
  }

  context.clearRect(0, 0, width, height)
  context.lineWidth = 1
  context.lineJoin = 'round'
  context.fillStyle = '#dfedfa70'
  context.strokeStyle = '#aac3df66'
  for (const [x, y, blockWidth, blockHeight] of buildings) {
    context.fillRect(x * xScale, y * yScale, blockWidth * xScale, blockHeight * yScale)
    context.strokeRect(x * xScale, y * yScale, blockWidth * xScale, blockHeight * yScale)
  }

  paths.forEach((path, index) => {
    context.strokeStyle = index === 0 ? '#73a3d2' : '#a1bddb'
    context.lineWidth = index === 0 ? 1.5 : 1
    context.beginPath()
    context.moveTo(path[0][0] * xScale, path[0][1] * yScale)
    for (const [x, y] of path.slice(1)) context.lineTo(x * xScale, y * yScale)
    context.stroke()
  })

  for (const [x, y] of nodes) {
    dot(x, y, 3.6, '#f8fbff')
    dot(x, y, 2.3, '#5789bd')
  }
  for (const { route, offset, duration, size } of signals) {
    const [x, y] = routePoint(route, (offset + seconds / duration) % 1)
    dot(x, y, size + 3, '#2679cf26')
    dot(x, y, size, '#2374c6')
  }
}

function tick(now) {
  if (!lastPaint || now - lastPaint >= 1000 / 30) {
    if (lastPaint) phase += (now - lastPaint) / 1000
    draw(phase)
    lastPaint = now
  }
  frame = requestAnimationFrame(tick)
}

function updateMotion() {
  if (frame) cancelAnimationFrame(frame)
  frame = 0
  lastPaint = 0
  if (visible && !document.hidden && !motion.matches) frame = requestAnimationFrame(tick)
  else if (motion.matches) draw(0)
}

onMounted(() => {
  const element = canvas.value
  context = element.getContext('2d')
  if (!context) return
  sizeObserver = new ResizeObserver(([entry]) => {
    width = entry.contentRect.width
    height = entry.contentRect.height
    const ratio = Math.min(window.devicePixelRatio || 1, 2)
    element.width = Math.ceil(width * ratio)
    element.height = Math.ceil(height * ratio)
    context.setTransform(ratio, 0, 0, ratio, 0, 0)
    draw(motion.matches ? 0 : phase)
  })
  sizeObserver.observe(element)
  visibilityObserver = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting
    updateMotion()
  })
  visibilityObserver.observe(element)
  motion.addEventListener('change', updateMotion)
  document.addEventListener('visibilitychange', updateMotion)
})

onUnmounted(() => {
  if (frame) cancelAnimationFrame(frame)
  sizeObserver?.disconnect()
  visibilityObserver?.disconnect()
  motion.removeEventListener('change', updateMotion)
  document.removeEventListener('visibilitychange', updateMotion)
})
</script>

<template>
  <div class="locator" aria-hidden="true">
    <canvas ref="canvas" class="locator-canvas"></canvas>
    <span class="locator-mark"><img src="/icon.png" alt="" width="96" height="96"></span>
  </div>
</template>
