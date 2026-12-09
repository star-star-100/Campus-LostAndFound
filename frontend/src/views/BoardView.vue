<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ArrowDownWideNarrow, ArrowUpRight, CalendarDays, ChevronLeft,
  ChevronRight, CircleAlert, LayoutGrid, List, ListFilter, MapPin, Search, X } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { useCampus } from '../campus'
import DateField from '../components/DateField.vue'
import ItemPhoto from '../components/ItemPhoto.vue'
import SelectField from '../components/SelectField.vue'
import SignalField from '../components/SignalField.vue'
import { formatOccurrence, itemLabel, itemStatus, kindLabel, localDateBoundary } from '../ui'

const { catalog, change, itemLayout, publish, show, loadCatalog, handleError } = useCampus()
const route = useRoute()
const router = useRouter()
const cards = ref([])
const total = ref(0)
const stats = ref(null)
const filter = reactive({ category: '', location: '', since: '', status: '', order: 'newest', page: 1 })
const busy = ref(true)
const error = ref('')
const pageSize = 9
const publicBoards = new Set(['board', 'lost', 'found'])
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const kind = computed(() => route.meta.kind)
const mine = computed(() => Boolean(route.meta.mine))
const favorites = computed(() => Boolean(route.meta.favorites))
const query = computed(() => typeof route.query.q === 'string' ? route.query.q : '')
const hero = computed(() => route.name === 'board' && !query.value)
const searchInput = ref(null)
const term = ref(query.value)
const filterCount = computed(() => ['category', 'location', 'since', 'status'].filter(field => filter[field]).length)
const sortOptions = [{ value: 'newest', label: '最新发生' }, { value: 'oldest', label: '最早发生' }]
const statusOptions = [{ value: '', label: '全部状态' }, ...Object.entries(itemStatus).map(([value, label]) => ({ value, label }))]
const categoryOptions = computed(() => catalogOptions('全部分类', catalog.value.categories))
const locationOptions = computed(() => catalogOptions('全部地点', catalog.value.locations))
const statsCards = [
  { key: 'lost', label: '正在寻找' },
  { key: 'found', label: '等待认领' },
  { key: 'returned', label: '已成功归还' },
]
const conditionText = computed(() => {
  const parts = []
  if (query.value) parts.push(`关键词「${query.value}」`)
  if (filter.category) parts.push(categoryOptions.value.find(row => row.value === filter.category)?.label)
  if (filter.location) parts.push(locationOptions.value.find(row => row.value === filter.location)?.label)
  if (filter.since) parts.push(`${filter.since} 起`)
  if (filter.status) parts.push(statusOptions.find(row => row.value === filter.status)?.label)
  return parts.filter(Boolean).join(' · ')
})

function catalogOptions(label, rows) {
  return [{ value: '', label }, ...rows.map(row => ({ value: row.id, label: row.name }))]
}

function setFilter(name, value) {
  filter[name] = value
  filter.page = 1
}

function reset() {
  Object.assign(filter, { category: '', location: '', since: '', status: '', order: 'newest', page: 1 })
}

function submitSearch() {
  const value = term.value.trim()
  router.push({ name: route.name, query: value ? { q: value } : {} })
}

function clearSearch() {
  term.value = ''
  submitSearch()
  searchInput.value?.focus()
}

function showStatus(item) {
  return item.status !== 'open' || item.review_state !== 'approved' || item.disposition !== 'active'
}

watch(query, value => { term.value = value })
watch(() => route.name, (name, previous) => {
  if (publicBoards.has(name) && publicBoards.has(previous)) filter.page = 1
  else reset()
}, { flush: 'sync' })
watch(query, () => { filter.page = 1 }, { flush: 'sync' })
watch([change, hero], () => {
  if (hero.value) api('/board/stats').then(value => { stats.value = value }).catch(() => { stats.value = null })
}, { immediate: true })

const requestQuery = computed(() => {
  const params = new URLSearchParams({
    page: filter.page, page_size: pageSize, order: filter.order,
  })
  if (kind.value) params.set('kind', kind.value)
  if (mine.value) params.set('mine', 'true')
  if (favorites.value) params.set('favorites', 'true')
  if (query.value) params.set('q', query.value)
  for (const field of ['category', 'location', 'status']) {
    if (filter[field]) params.set(field, filter[field])
  }
  if (filter.since) params.set('since', localDateBoundary(filter.since))
  return params.toString()
})

const retries = ref(0)
watch([requestQuery, change, retries], async ([queryString], _, onCleanup) => {
  const request = new AbortController()
  onCleanup(() => request.abort())
  busy.value = true
  error.value = ''
  try {
    const page = await api('/items?' + queryString, { signal: request.signal })
    cards.value = page.results
    total.value = page.total
    if (filter.page > pageCount.value) filter.page = pageCount.value
  } catch (failure) {
    if (failure.name !== 'AbortError') {
      error.value = failure.message
      handleError(failure)
    }
  } finally {
    if (!request.signal.aborted) busy.value = false
  }
}, { immediate: true })

function retry() {
  retries.value++
  loadCatalog().catch(() => {})
}
</script>

<template>
  <section v-if="hero" class="hall-head">
    <div class="hall-copy">
      <h1>校园失物大厅</h1>
      <p>查找校园里的失物线索，或发布你遗失、拾获的物品。</p>
    </div>
    <div class="hall-stats" aria-label="物品统计">
      <div v-for="stat in statsCards" :key="stat.key">
        <b>{{ stats?.[stat.key] ?? '—' }}</b><span>{{ stat.label }}</span>
      </div>
    </div>
    <SignalField />
  </section>

  <section class="board">
    <div v-if="!hero" class="section-heading">
      <div>
        <h1>{{ query ? '搜索结果' : route.meta.title }}</h1>
        <p v-if="query">关键词「{{ query }}」</p>
        <p v-else-if="mine">查看、编辑或撤回你发布的物品。</p>
        <p v-else-if="favorites">查看你收藏的公开物品。</p>
        <p v-else-if="kind">{{ kind === 'lost' ? '看到这些失物时，可以发布拾获信息。' : '找到疑似属于你的物品后，可以提交认领申请。' }}</p>
      </div>
    </div>

    <div class="board-controls">
      <form v-if="!mine && !favorites" class="hall-search" role="search" @submit.prevent="submitSearch">
        <Search :size="18" aria-hidden="true" />
        <input ref="searchInput" v-model="term" data-hall-search type="search" maxlength="100" autocomplete="off"
          aria-label="搜索物品名称、地点或线索" placeholder="搜索物品名称、地点或线索">
        <kbd v-if="!term">Ctrl K</kbd>
        <button v-if="term" type="button" class="search-clear" aria-label="清空搜索" @click="clearSearch"><X :size="16" /></button>
        <button type="submit" class="button primary search-submit">搜索</button>
      </form>

      <div class="filter-row">
        <div v-if="!mine && !favorites" class="segmented" aria-label="物品类型">
          <RouterLink :to="{ name: 'board', query: route.query }" :class="{ active: !kind }">全部</RouterLink>
          <RouterLink :to="{ name: 'lost', query: route.query }" :class="{ active: kind === 'lost' }">寻物</RouterLink>
          <RouterLink :to="{ name: 'found', query: route.query }" :class="{ active: kind === 'found' }">招领</RouterLink>
        </div>
        <span v-else class="filter-caption"><ListFilter :size="17" />{{ favorites ? '筛选收藏' : '筛选发布' }}</span>
        <div class="filters">
          <SelectField data-field="location" label="发生地点" :model-value="filter.location" :options="locationOptions" @update:model-value="setFilter('location', $event)" />
          <SelectField data-field="category" label="物品分类" :model-value="filter.category" :options="categoryOptions" @update:model-value="setFilter('category', $event)" />
          <SelectField v-if="mine" data-field="status" label="发布状态" :model-value="filter.status" :options="statusOptions" @update:model-value="setFilter('status', $event)" />
          <DateField data-field="date" label="起始日期" compact clearable :model-value="filter.since" @update:model-value="setFilter('since', $event)" />
        </div>
        <div class="view-tools">
          <SelectField class="sort-select" label="排序" :model-value="filter.order" :options="sortOptions"
            @update:model-value="setFilter('order', $event)">
            <template #leading><ArrowDownWideNarrow :size="16" /></template>
          </SelectField>
          <div class="view-toggle" role="group" aria-label="显示方式">
            <button type="button" aria-label="卡片视图" title="卡片视图" :aria-pressed="itemLayout === 'grid'" @click="itemLayout = 'grid'"><LayoutGrid :size="17" /></button>
            <button type="button" aria-label="列表视图" title="列表视图" :aria-pressed="itemLayout === 'list'" @click="itemLayout = 'list'"><List :size="18" /></button>
          </div>
          <button v-if="filterCount" class="clear-filters" type="button" @click="reset"><X :size="15" />清除筛选</button>
        </div>
      </div>

      <p class="result-line" aria-live="polite">
        <template v-if="error">共 {{ total }} 件</template>
        <template v-else-if="busy && !total">正在加载物品…</template>
        <template v-else>共 {{ total }} 件物品<template v-if="conditionText"> · 当前条件：{{ conditionText }}</template></template>
      </p>
    </div>

    <div v-if="error" class="empty-state compact">
      <span class="empty-icon"><CircleAlert :size="24" /></span><h3>无法加载物品</h3><p>{{ error }}</p>
      <button type="button" class="button secondary" @click="retry">重试</button>
    </div>
    <div v-else-if="busy && !cards.length" class="cards-grid" :class="{ 'list-mode': itemLayout === 'list' }" aria-busy="true">
      <div v-for="n in pageSize" :key="n" class="item-card skeleton" aria-hidden="true">
        <div class="item-visual"><div class="item-image skeleton-block"></div></div>
        <div class="card-content">
          <div class="skeleton-title skeleton-block"></div>
          <div class="skeleton-meta skeleton-block"></div>
          <div class="card-labels"><div class="skeleton-tag skeleton-block"></div></div>
        </div>
      </div>
    </div>
    <div v-else-if="!cards.length" class="empty-state compact">
      <span class="empty-icon"><Search :size="24" /></span>
      <h3>{{ mine ? '暂无发布记录' : '没有符合条件的物品' }}</h3>
      <p v-if="!mine && conditionText">当前条件：{{ conditionText }}</p>
      <button v-if="mine" class="button primary" type="button" @click="publish()">发布信息</button>
      <button v-else-if="query" class="button secondary" type="button" @click="clearSearch">清空搜索</button>
      <button v-else-if="filterCount" class="button secondary" type="button" @click="reset">清除筛选</button>
    </div>
    <div v-else class="cards-grid" :class="{ 'list-mode': itemLayout === 'list' }" :aria-busy="busy">
      <button v-for="item in cards" :key="item.id" type="button" class="item-card" @click="show('item', { id: item.id })">
        <div class="item-visual"><ItemPhoto :item="item" thumbnail /></div>
        <div class="card-content">
          <h3 class="card-title">{{ item.title }}</h3>
          <div class="card-meta">
            <span><MapPin :size="14" aria-hidden="true" />{{ item.location.name }}</span>
            <span><CalendarDays :size="14" aria-hidden="true" />{{ formatOccurrence(item, true) }}</span>
          </div>
          <div class="card-labels">
            <span class="kind-pill" :class="item.kind">{{ kindLabel[item.kind] }}</span>
            <span v-if="showStatus(item)" class="status" :class="item.status">{{ itemLabel(item) }}</span>
            <span class="category-name">{{ item.category.name }}</span>
            <ArrowUpRight class="card-open" :size="16" aria-hidden="true" />
          </div>
        </div>
      </button>
    </div>

    <div v-if="!error && pageCount > 1" class="pagination">
      <span>第 {{ filter.page }} / {{ pageCount }} 页</span>
      <div>
        <button class="icon-button" aria-label="上一页" type="button" :disabled="filter.page === 1 || busy" @click="filter.page--"><ChevronLeft :size="18" /></button>
        <span>{{ filter.page }} / {{ pageCount }}</span>
        <button class="icon-button" aria-label="下一页" type="button" :disabled="filter.page === pageCount || busy" @click="filter.page++"><ChevronRight :size="18" /></button>
      </div>
    </div>
  </section>
</template>
