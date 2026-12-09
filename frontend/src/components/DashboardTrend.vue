<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { init, use } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

use([LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])
const props = defineProps({ rows: { type: Array, required: true } })
const plot = ref(null)
let chart
let observer

function draw() {
  if (!chart) return
  chart.setOption({
    animation: false,
    color: ['#246ab6', '#729bc3'],
    legend: { top: 0 },
    tooltip: { trigger: 'axis', renderMode: 'richText' },
    grid: { left: 45, right: 16, top: 42, bottom: 32 },
    xAxis: { type: 'category', data: props.rows.map(row => row.day.slice(5)) },
    yAxis: { type: 'value', minInterval: 1 },
    series: [
      { name: '发布', type: 'line', data: props.rows.map(row => row.published), showSymbol: false },
      { name: '其中已归还', type: 'line', data: props.rows.map(row => row.returned), showSymbol: false, lineStyle: { type: 'dashed' } },
    ],
  })
}

onMounted(() => {
  chart = init(plot.value)
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(plot.value)
  draw()
})
watch(() => props.rows, draw)
onUnmounted(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <section class="chart-card" aria-labelledby="trend-title">
    <h2 id="trend-title">近 30 天发布趋势</h2>
    <div ref="plot" class="chart-trend" aria-hidden="true"></div>
    <details>
      <summary>查看每日统计</summary>
      <div class="table-wrap">
        <table>
          <thead><tr><th>发布日期</th><th>发布</th><th>其中已归还</th></tr></thead>
          <tbody><tr v-for="row in rows" :key="row.day"><th scope="row">{{ row.day }}</th><td>{{ row.published }}</td><td>{{ row.returned }}</td></tr></tbody>
        </table>
      </div>
    </details>
  </section>
</template>
