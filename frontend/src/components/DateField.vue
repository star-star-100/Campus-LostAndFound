<script setup>
import { computed, nextTick, ref } from 'vue'
import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from '@lucide/vue'
import { localInputDate } from '../ui'
import { useFieldPopover } from '../useFieldPopover'

const props = defineProps({
  label: { type: String, required: true },
  max: { type: String, default: '' },
  clearable: Boolean,
  compact: Boolean,
})
const model = defineModel({ type: String, default: '' })
const { popupId, trigger, panel, open, onBeforeToggle, close } = useFieldPopover({
  minWidth: 296, preferredHeight: 364, matchTrigger: false,
})
const today = localInputDate(Date.now()).slice(0, 10)
const weekdayNames = ['一', '二', '三', '四', '五', '六', '日']
const parseDay = (value) => new Date(`${value}T00:00:00Z`)
const isoDay = (value) => value.toISOString().slice(0, 10)
const fullFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: 'UTC', year: 'numeric', month: 'long', day: 'numeric' })
const shortFormat = new Intl.DateTimeFormat('zh-CN', { timeZone: 'UTC', month: 'long', day: 'numeric' })
const visibleMonth = ref(today.slice(0, 7) + '-01')
const focusedDay = ref(today)
const chooseMonth = ref(false)

function moveMonth(value, amount) {
  const day = parseDay(value)
  day.setUTCMonth(day.getUTCMonth() + amount, 1)
  return isoDay(day)
}

const header = computed(() => {
  const day = parseDay(visibleMonth.value)
  const year = day.getUTCFullYear()
  return chooseMonth.value ? `${year}年` : `${year}年${day.getUTCMonth() + 1}月`
})
const monthStep = computed(() => chooseMonth.value ? 12 : 1)
const canGoNext = computed(() => !props.max || moveMonth(visibleMonth.value, monthStep.value).slice(0, chooseMonth.value ? 4 : 7)
  <= props.max.slice(0, chooseMonth.value ? 4 : 7))
const firstWeekBlank = computed(() => (parseDay(visibleMonth.value).getUTCDay() + 6) % 7)
const days = computed(() => {
  const last = parseDay(moveMonth(visibleMonth.value, 1))
  last.setUTCDate(0)
  return Array.from({ length: last.getUTCDate() }, (_, index) => `${visibleMonth.value.slice(0, 8)}${String(index + 1).padStart(2, '0')}`)
})
const display = computed(() => model.value ? (props.compact ? shortFormat : fullFormat).format(parseDay(model.value)) : props.label)

function beforeToggle(event) {
  if (event.newState === 'open') {
    focusedDay.value = model.value || today
    visibleMonth.value = focusedDay.value.slice(0, 7) + '-01'
    chooseMonth.value = false
  }
  onBeforeToggle(event)
}

function focusDay() {
  nextTick(() => panel.value?.querySelector(`[data-date="${focusedDay.value}"]`)?.focus({ preventScroll: true }))
}

function shiftMonth(amount) {
  visibleMonth.value = moveMonth(visibleMonth.value, amount)
  focusedDay.value = visibleMonth.value
}

function setMonth(month) {
  const value = `${visibleMonth.value.slice(0, 4)}-${String(month).padStart(2, '0')}-01`
  visibleMonth.value = value
  focusedDay.value = value
  chooseMonth.value = false
  focusDay()
}

function pick(value) {
  model.value = value
  close(true)
}

function dateKeydown(event, value) {
  const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key]
  if (!step) return
  event.preventDefault()
  const day = parseDay(value)
  day.setUTCDate(day.getUTCDate() + step)
  const next = isoDay(day)
  if (props.max && next > props.max) return
  visibleMonth.value = next.slice(0, 7) + '-01'
  focusedDay.value = next
  focusDay()
}
</script>

<template>
  <div class="field-control date-field">
    <button ref="trigger" type="button" class="field-trigger" :aria-label="`${label}${model ? ' ' + display : ''}`"
      aria-haspopup="dialog" :aria-controls="popupId" :aria-expanded="open" :popovertarget="popupId">
      <CalendarDays :size="16" />
      <span class="field-value" :class="{ placeholder: !model }">{{ display }}</span>
      <ChevronDown class="field-chevron" :size="15" />
    </button>
    <div :id="popupId" ref="panel" class="field-popup calendar-popup" popover="auto" role="dialog" :aria-label="label"
      @beforetoggle="beforeToggle" @toggle="event => { if (event.newState === 'open') focusDay() }" @keydown.esc.stop.prevent="close(true)">
      <div class="calendar-head">
        <button type="button" class="calendar-nav" :aria-label="chooseMonth ? '上一年' : '上个月'" @click="shiftMonth(-monthStep)"><ChevronLeft :size="17" /></button>
        <button type="button" class="calendar-caption" :aria-expanded="chooseMonth"
          :aria-label="chooseMonth ? `${header}，返回日期选择` : `${header}，选择月份`" @click="chooseMonth = !chooseMonth">
          {{ header }} <ChevronDown :size="14" />
        </button>
        <button type="button" class="calendar-nav" :aria-label="chooseMonth ? '下一年' : '下个月'" :disabled="!canGoNext" @click="shiftMonth(monthStep)"><ChevronRight :size="17" /></button>
      </div>
      <div v-if="chooseMonth" class="calendar-months" aria-label="月份">
        <button v-for="month in 12" :key="month" type="button"
          :disabled="Boolean(max && `${visibleMonth.slice(0, 4)}-${String(month).padStart(2, '0')}` > max.slice(0, 7))"
          @click="setMonth(month)">{{ month }}月</button>
      </div>
      <div v-else class="calendar-days">
        <span v-for="name in weekdayNames" :key="name" class="calendar-weekday">{{ name }}</span>
        <span v-for="n in firstWeekBlank" :key="'blank-' + n" aria-hidden="true"></span>
        <button v-for="day in days" :key="day" type="button" :data-date="day"
          :aria-label="fullFormat.format(parseDay(day))" :aria-pressed="day === model" :aria-current="day === today ? 'date' : undefined"
          :tabindex="day === focusedDay ? 0 : -1" :disabled="Boolean(max && day > max)"
          @keydown="dateKeydown($event, day)" @click="pick(day)">{{ Number(day.slice(-2)) }}</button>
      </div>
      <div class="calendar-footer">
        <button v-if="clearable" type="button" @click="pick('')">清除</button>
        <button type="button" @click="pick(today)">今天</button>
      </div>
    </div>
  </div>
</template>
