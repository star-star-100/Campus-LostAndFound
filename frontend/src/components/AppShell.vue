<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Bell, ChevronDown, CircleHelp, Compass, FileText, LayoutGrid, LocateFixed, Menu, PackageCheck,
  PackageSearch, Plus, Search, ShieldCheck, Sparkles, UserRound, X } from '@lucide/vue'
import { useCampus } from '../campus'
import { roles } from '../ui'

const { user, ready, canReview, unread, demo, show, publish, syncNotifications } = useCampus()
const route = useRoute()
const router = useRouter()
const input = ref(null)
const query = ref('')
const menu = ref(false)
const boardRoutes = [
  { to: '/', icon: LayoutGrid, label: '全部物品' },
  { to: '/lost', icon: Search, label: '寻物启事' },
  { to: '/found', icon: PackageCheck, label: '失物招领' },
]
const personalRoutes = [
  { to: '/my-items', icon: FileText, label: '我的发布' },
  { to: '/my-claims', icon: PackageSearch, label: '我的认领' },
  { to: '/matches', icon: Sparkles, label: '匹配线索' },
  { to: '/notifications', icon: Bell, label: '消息通知' },
]
const title = computed(() => route.meta.title)
const access = computed(() => {
  if (!route.meta.login && !route.meta.staff) return 'ok'
  if (!ready.value) return 'loading'
  if (!user.value) return 'login'
  if (route.meta.staff && !canReview.value) return 'denied'
  return 'ok'
})

watch(() => route.fullPath, () => {
  menu.value = false
  query.value = typeof route.query.q === 'string' ? route.query.q : ''
  syncNotifications()
}, { immediate: true })

function search() {
  const name = ['lost', 'found'].includes(route.name) ? route.name : 'board'
  router.push({ name, query: query.value.trim() ? { q: query.value.trim() } : {} })
}

function shortcut(event) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
    event.preventDefault()
    input.value?.focus()
    input.value?.select()
  }
}

onMounted(() => window.addEventListener('keydown', shortcut))
onUnmounted(() => window.removeEventListener('keydown', shortcut))
</script>

<template>
  <div class="layout">
    <button v-if="menu" class="mobile-overlay" type="button" aria-label="关闭导航" @click="menu = false"></button>
    <aside class="sidebar" :class="{ 'sidebar-open': menu }">
      <RouterLink class="brand" to="/">
        <span class="brand-icon"><LocateFixed :size="23" :stroke-width="1.8" /></span>
        <span><strong>拾回</strong><small>校园失物招领</small></span>
      </RouterLink>
      <nav aria-label="主导航">
        <p class="nav-heading">失物大厅</p>
        <RouterLink v-for="link in boardRoutes" :key="link.to" :to="link.to" class="nav-link" exact-active-class="selected">
          <component :is="link.icon" :size="18" /><span>{{ link.label }}</span>
        </RouterLink>
        <p class="nav-heading personal-heading">个人中心</p>
        <RouterLink v-for="link in personalRoutes" :key="link.to" :to="link.to" class="nav-link" exact-active-class="selected">
          <component :is="link.icon" :size="18" /><span>{{ link.label }}</span>
          <span v-if="link.to === '/notifications' && unread" class="nav-count">{{ unread > 99 ? '99+' : unread }}</span>
        </RouterLink>
        <template v-if="canReview">
          <p class="nav-heading personal-heading">管理</p>
          <RouterLink to="/management" class="nav-link" exact-active-class="selected"><ShieldCheck :size="18" />工作人员工作台</RouterLink>
        </template>
      </nav>
      <div class="sidebar-bottom">
        <button class="help-link" type="button" @click="show('help')"><CircleHelp :size="17" /> 使用帮助</button>
        <p v-if="demo" class="demo-state"><span></span> 演示数据库</p>
      </div>
    </aside>

    <div class="workspace">
      <header class="topbar">
        <button class="icon-button mobile-menu" type="button" aria-label="打开导航" @click="menu = !menu"><Menu :size="22" /></button>
        <div class="top-title"><Compass :size="17" />{{ title }}</div>
        <form class="global-search" role="search" @submit.prevent="search">
          <button type="submit" aria-label="搜索"><Search :size="18" /></button>
          <input ref="input" v-model="query" maxlength="100" aria-label="搜索物品" placeholder="搜索物品名称或线索">
          <button v-if="query" type="button" aria-label="清空搜索" @click="query = ''; search()"><X :size="16" /></button>
          <kbd v-else>Ctrl K</kbd>
        </form>
        <div class="top-actions">
          <RouterLink to="/notifications" class="icon-button notice-button" aria-label="消息通知">
            <Bell :size="20" /><i v-if="unread"></i>
          </RouterLink>
          <button class="button primary top-publish" type="button" @click="publish()"><Plus :size="18" /><span>发布信息</span></button>
          <button class="account-button" type="button" @click="show(user ? 'profile' : 'auth')">
            <span class="avatar"><template v-if="user">{{ user.name.slice(0, 1) }}</template><UserRound v-else :size="18" /></span>
            <span class="account-label"><strong>{{ user?.name || '登录' }}</strong><small v-if="user">{{ roles[user.role] }}</small></span>
            <ChevronDown v-if="user" :size="14" class="account-chevron" />
          </button>
        </div>
      </header>
      <main class="content" id="main">
        <slot v-if="access === 'ok'" />
        <div v-else class="empty-state">
          <span class="empty-icon"><UserRound :size="25" /></span>
          <h1>{{ { loading: '正在加载', login: '登录后查看' , denied: '此页面需要工作人员权限' }[access] }}</h1>
          <p v-if="access === 'login'">登录后即可查看个人发布、认领进度和通知。</p>
          <button v-if="access === 'login'" class="button primary" type="button" @click="show('auth')">登录账号</button>
          <RouterLink v-if="access === 'denied'" class="button secondary" to="/">返回失物大厅</RouterLink>
        </div>
      </main>
    </div>
  </div>
</template>
