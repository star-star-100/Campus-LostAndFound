<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ArrowDownWideNarrow, ArrowUpRight, CalendarDays, CheckCheck, ChevronLeft,
  ChevronRight, CircleAlert, LayoutGrid, List, ListFilter, LocateFixed, MapPin, PackageCheck, PackageOpen, Plus, Search, X } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { useCampus } from '../campus'
import DateField from '../components/DateField.vue'
import ItemPhoto from '../components/ItemPhoto.vue'
import SelectField from '../components/SelectField.vue'
import { formatOccurrence, itemStatus, kindLabel, localDateBoundary } from '../ui'

const { catalog, change, itemLayout, publish, show, loadCatalog, handleError } = useCampus()
const route = useRoute()
const cards = ref([])
const total = ref(0)
const stats = ref(null)
const filter = reactive({ category: '', location: '', since: '', status: '', order: 'newest', page: 1 })
const busy = ref(true)
const error = ref('')
const pageSize = 9
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const kind = computed(() => route.meta.kind)
const mine = computed(() => Boolean(route.meta.mine))
const query = computed(() => typeof route.query.q === 'string' ? route.query.q : '')
const hero = computed(() => route.name === 'board' && !query.value)
const sortOptions = [{ value: 'newest', label: '最新发生' }, { value: 'oldest', label: '最早发生' }]
const statusOptions = [{ value: '', label: '全部状态' }, ...Object.entries(itemStatus).map(([value, label]) => ({ value, label }))]
const categoryOptions = computed(() => catalogOptions('全部分类', catalog.value.categories))
const locationOptions = computed(() => catalogOptions('全部地点', catalog.value.locations))
const statsCards = [
  { key: 'lost', label: '正在寻找', icon: Search, tone: 'amber' },
  { key: 'found', label: '等待认领', icon: PackageOpen, tone: 'blue' },
  { key: 'returned', label: '已成功归还', icon: CheckCheck, tone: 'green' },
]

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

watch(() => route.name, reset, { flush: 'sync' })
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
  <section v-if="hero" class="hero">
    <div class="hero-content">
      <h1>校园失物大厅</h1>
      <p>查找校园里的失物线索，或发布你遗失、拾获的物品。</p>
      <div class="hero-actions">
        <button class="button hero-primary" type="button" @click="publish('lost')"><Plus :size="17" />发布寻物</button>
        <button class="button hero-secondary" type="button" @click="publish('found')"><PackageCheck :size="17" />登记拾获</button>
      </div>
    </div>
    <div class="locator" aria-hidden="true">
      <div class="locator-diagram">
        <span class="locator-axis horizontal"></span><span class="locator-axis vertical"></span>
        <span class="locator-ring outer"></span><span class="locator-ring inner"></span>
        <span class="locator-point"></span>
        <span class="locator-mark"><LocateFixed :size="38" :stroke-width="1.6" /></span>
      </div>
    </div>
  </section>

  <section v-if="hero" class="summary-grid home-summary" aria-label="物品统计">
    <div v-for="stat in statsCards" :key="stat.key" class="summary-tile">
      <span class="summary-icon" :class="stat.tone"><component :is="stat.icon" :size="22" :stroke-width="1.75" /></span>
      <div><strong>{{ stats?.[stat.key] ?? '—' }}</strong><span>{{ stat.label }}</span></div>
    </div>
  </section>

  <section class="board">
    <div class="section-heading">
      <div>
        <h2 v-if="hero">物品公告 <small v-if="!busy && total">{{ total }} 件</small></h2>
        <h1 v-else>{{ query ? '搜索结果' : route.meta.title }}</h1>
        <p v-if="query">关键词「{{ query }}」</p>
        <p v-else-if="mine">查看、编辑或撤回你发布的物品。</p>
        <p v-else-if="kind">{{ kind === 'lost' ? '看到这些失物时，可以发布拾获信息。' : '找到疑似属于你的物品后，可以提交认领申请。' }}</p>
      </div>
      <div class="board-tools">
        <SelectField class="sort-select" label="排序" :model-value="filter.order" :options="sortOptions"
          @update:model-value="setFilter('order', $event)">
          <template #leading><ArrowDownWideNarrow :size="16" /></template>
        </SelectField>
        <div class="view-toggle" role="group" aria-label="显示方式">
          <button type="button" aria-label="卡片视图" title="卡片视图" :aria-pressed="itemLayout === 'grid'" @click="itemLayout = 'grid'"><LayoutGrid :size="17" /></button>
          <button type="button" aria-label="列表视图" title="列表视图" :aria-pressed="itemLayout === 'list'" @click="itemLayout = 'list'"><List :size="18" /></button>
        </div>
      </div>
    </div>
    <div class="board-toolbar">
      <div v-if="!mine" class="segmented" aria-label="物品类型">
        <RouterLink :to="{ name: 'board', query: route.query }" :class="{ active: !kind }">全部</RouterLink>
        <RouterLink :to="{ name: 'lost', query: route.query }" :class="{ active: kind === 'lost' }">寻物</RouterLink>
        <RouterLink :to="{ name: 'found', query: route.query }" :class="{ active: kind === 'found' }">招领</RouterLink>
      </div>
      <span v-else class="filter-caption"><ListFilter :size="17" /> 筛选发布</span>
      <div class="filters">
        <SelectField label="物品分类" :model-value="filter.category" :options="categoryOptions" @update:model-value="setFilter('category', $event)" />
        <SelectField label="发生地点" :model-value="filter.location" :options="locationOptions" @update:model-value="setFilter('location', $event)" />
        <SelectField v-if="mine" label="发布状态" :model-value="filter.status" :options="statusOptions" @update:model-value="setFilter('status', $event)" />
        <DateField label="起始日期" compact clearable :model-value="filter.since" @update:model-value="setFilter('since', $event)" />
        <button v-if="filter.category || filter.location || filter.since || filter.status" class="icon-button" aria-label="清除筛选" type="button" @click="reset"><X :size="18" /></button>
      </div>
    </div>

    <div v-if="error" class="empty-state compact">
      <span class="empty-icon"><CircleAlert :size="24" /></span><h3>无法加载物品</h3><p>{{ error }}</p>
      <button type="button" class="button secondary" @click="retry">重试</button>
    </div>
    <div v-else-if="busy && !cards.length" class="cards-grid" aria-busy="true" aria-label="正在加载物品"><div v-for="n in 3" :key="n" class="skeleton"></div></div>
    <div v-else-if="!cards.length" class="empty-state compact">
      <span class="empty-icon"><Search :size="24" /></span><h3>{{ mine ? '暂无发布记录' : '没有符合条件的物品' }}</h3>
      <button v-if="mine" class="button primary" type="button" @click="publish()">发布信息</button>
      <RouterLink v-else-if="query" :to="{ name: route.name }" class="button secondary">清空搜索</RouterLink>
      <button v-else class="button secondary" type="button" @click="reset">清除筛选</button>
    </div>
    <div v-else class="cards-grid" :class="{ 'list-mode': itemLayout === 'list' }" :aria-busy="busy">
      <button v-for="item in cards" :key="item.id" type="button" class="item-card" @click="show('item', { id: item.id })">
        <div class="item-visual"><ItemPhoto :item="item" thumbnail /></div>
        <div class="card-content">
          <div class="card-labels">
            <span class="kind-pill" :class="item.kind">{{ kindLabel[item.kind] }}</span>
            <span v-if="item.status !== 'open'" class="status" :class="item.status">{{ itemStatus[item.status] }}</span>
          </div>
          <div class="card-title-row"><h3>{{ item.title }}</h3><ArrowUpRight :size="17" /></div>
          <span class="category-name">{{ item.category.name }}</span>
          <div class="card-meta">
            <span><MapPin :size="14" />{{ item.location.name }}</span>
            <span><CalendarDays :size="14" />{{ formatOccurrence(item, true) }}</span>
          </div>
        </div>
      </button>
    </div>
    <div v-if="!error && total" class="pagination">
      <span>共 {{ total }} 件物品</span>
      <div v-if="pageCount > 1">
        <button class="icon-button" aria-label="上一页" type="button" :disabled="filter.page === 1 || busy" @click="filter.page--"><ChevronLeft :size="18" /></button>
        <span>{{ filter.page }} / {{ pageCount }}</span>
        <button class="icon-button" aria-label="下一页" type="button" :disabled="filter.page === pageCount || busy" @click="filter.page++"><ChevronRight :size="18" /></button>
      </div>
    </div>
  </section>
</template>
