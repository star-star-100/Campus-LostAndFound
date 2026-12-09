<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Bell, Bookmark, ChevronDown, CircleHelp, Compass, FileText, LayoutGrid, Menu, PackageCheck,
  PackageSearch, Plus, Search, ShieldCheck, Sparkles, UserRound } from '@lucide/vue'
import { useCampus } from '../campus'
import { roles } from '../ui'
import NavigationReveal from './NavigationReveal.vue'

const { user, ready, canReview, unread, demo, show, publish, syncNotifications } = useCampus()
const route = useRoute()
const web = import.meta.env.MODE === 'web'
const menu = ref(false)
const menuButton = ref(null)
const sidebar = ref(null)
const workspace = ref(null)
const windowOverlay = navigator.windowControlsOverlay
const customTitleBar = ref(Boolean(windowOverlay?.visible))
const boardRoutes = [
  { to: '/', icon: LayoutGrid, label: '全部物品' },
  { to: '/lost', icon: Search, label: '寻物启事' },
  { to: '/found', icon: PackageCheck, label: '失物招领' },
]
const personalRoutes = [
  { to: '/my-items', icon: FileText, label: '我的发布' },
  { to: '/favorites', icon: Bookmark, label: '我的收藏' },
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
  syncNotifications()
}, { immediate: true })

function closeMenu() {
  menu.value = false
  if (web) menuButton.value?.focus()
}

function toggleMenu() {
  if (menu.value) {
    closeMenu()
    return
  }
  menu.value = true
  if (web) nextTick(() => sidebar.value?.querySelector('nav a')?.focus())
}

function shortcut(event) {
  if (web && menu.value && event.key === 'Escape' && !document.querySelector('dialog[open]')) {
    event.preventDefault()
    closeMenu()
    return
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
    const field = document.querySelector('[data-hall-search]')
    if (!field) return
    event.preventDefault()
    field.focus()
    field.select()
  }
}

function syncTitleBar() {
  customTitleBar.value = Boolean(windowOverlay?.visible)
}

onMounted(() => {
  window.addEventListener('keydown', shortcut)
  windowOverlay?.addEventListener('geometrychange', syncTitleBar)
  syncTitleBar()
})
onUnmounted(() => {
  window.removeEventListener('keydown', shortcut)
  windowOverlay?.removeEventListener('geometrychange', syncTitleBar)
})
</script>

<template>
  <div class="layout" :class="{ 'web-shell': web }">
    <div v-if="customTitleBar" class="window-bar">
      <div class="window-caption">
        <img src="/icon.png" alt="" width="24" height="24">
        <span>拾物 · 校园失物招领</span>
      </div>
    </div>
    <button v-if="menu" class="mobile-overlay" type="button" aria-label="关闭导航" @click="closeMenu"></button>
    <aside ref="sidebar" :id="web ? 'web-navigation' : undefined" class="sidebar" :class="{ 'sidebar-open': menu }">
      <RouterLink v-if="!customTitleBar && !web" class="brand" to="/">
        <img class="brand-icon" src="/icon.png" alt="" width="42" height="42">
        <span><strong>拾物</strong><small>校园失物招领</small></span>
      </RouterLink>
      <NavigationReveal v-slot="{ reveal }" :enabled="!web" :target="workspace">
        <nav aria-label="主导航">
          <p class="nav-heading">失物大厅</p>
          <RouterLink v-for="link in boardRoutes" :key="link.to" :to="link.to" class="nav-link" exact-active-class="selected"
            @click.capture="reveal($event, link.to)">
            <component :is="link.icon" :size="18" /><span>{{ link.label }}</span>
          </RouterLink>
          <p class="nav-heading personal-heading">个人中心</p>
          <RouterLink v-for="link in personalRoutes" :key="link.to" :to="link.to" class="nav-link" exact-active-class="selected"
            @click.capture="reveal($event, link.to)">
            <component :is="link.icon" :size="18" /><span>{{ link.label }}</span>
            <span v-if="link.to === '/notifications' && unread" class="nav-count">{{ unread > 99 ? '99+' : unread }}</span>
          </RouterLink>
          <template v-if="canReview">
            <p class="nav-heading personal-heading">管理</p>
            <RouterLink to="/management" class="nav-link" exact-active-class="selected" @click.capture="reveal($event, '/management')">
              <ShieldCheck :size="18" />工作人员工作台
            </RouterLink>
          </template>
        </nav>
      </NavigationReveal>
      <div class="sidebar-bottom">
        <button class="help-link" type="button" @click="show('help')"><CircleHelp :size="17" /> 使用帮助</button>
        <p v-if="demo && !web" class="demo-state"><span></span> 演示数据库</p>
      </div>
    </aside>

    <div ref="workspace" class="workspace">
      <header class="topbar">
        <button ref="menuButton" class="icon-button mobile-menu" type="button" :aria-label="web && menu ? '关闭菜单' : '打开导航'"
          :aria-controls="web ? 'web-navigation' : undefined" :aria-expanded="web ? menu : undefined"
          @click="toggleMenu"><Menu :size="22" /></button>
        <RouterLink v-if="web" class="web-brand" to="/" aria-label="拾物 · 校园失物招领">
          <img src="/icon.png" alt="" width="34" height="34"><span>拾物</span>
        </RouterLink>
        <nav v-if="web" class="web-nav" aria-label="物品导航">
          <RouterLink v-for="link in boardRoutes" :key="link.to" :to="link.to" exact-active-class="selected">
            {{ link.label }}
          </RouterLink>
        </nav>
        <div v-else-if="route.name !== 'board'" class="top-title"><Compass :size="17" />{{ title }}</div>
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
      <footer v-if="web" class="web-footer">
        <span v-if="demo" class="demo-state"><span></span> 演示数据库</span>
        <button class="text-button" type="button" @click="show('help')"><CircleHelp :size="16" />使用帮助</button>
      </footer>
    </div>
  </div>
</template>
