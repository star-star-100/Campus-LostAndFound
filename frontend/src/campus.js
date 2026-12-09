import { computed, inject, onUnmounted, provide, ref, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from './api'

const campusKey = Symbol('campus')
const layoutCookie = 'campus_item_layout'

export function provideCampus() {
  const router = useRouter()
  const user = ref(null)
  const ready = ref(false)
  const demo = ref(false)
  const catalog = ref({ categories: [], locations: [], departments: [] })
  const unread = ref(0)
  const change = ref(0)
  // The local desktop service chooses a new port each time. Cookies are shared across its ports.
  const itemLayout = ref(document.cookie.split(';').some(entry => entry.trim() === `${layoutCookie}=list`) ? 'list' : 'grid')
  const dialog = shallowRef(null)
  const toast = ref('')
  const canReview = computed(() => ['staff', 'admin'].includes(user.value?.role))
  let afterLogin = null
  let timer
  let connection
  let reconnect

  watch(itemLayout, layout => {
    document.cookie = `${layoutCookie}=${layout}; Max-Age=31536000; Path=/; SameSite=Lax`
  })

  function disconnect() {
    clearTimeout(reconnect)
    const current = connection
    connection = null
    current?.close()
  }

  function connect(account) {
    if (user.value?.id !== account) return
    const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(`${scheme}//${location.host}/api/notifications/live`)
    connection = socket
    let last
    socket.addEventListener('message', event => {
      if (connection !== socket) return
      const value = JSON.parse(event.data)
      unread.value = value.unread
      if (last && (value.newest !== last.newest || value.unread !== last.unread)) {
        if (router.currentRoute.value.name === 'notifications') change.value++
        if (value.newest > last.newest) window.campusDesktop?.newNotification()
      }
      last = value
    })
    socket.addEventListener('close', event => {
      if (connection !== socket) return
      connection = null
      if (event.code === 4401) handleError({ status: 401 })
      else reconnect = setTimeout(() => connect(account), 8000)
    })
  }

  watch(() => user.value?.id, account => {
    disconnect()
    if (account) connect(account)
  })
  onUnmounted(disconnect)

  function tell(message) {
    toast.value = message
    clearTimeout(timer)
    timer = setTimeout(() => { toast.value = '' }, 4200)
  }

  function show(type, props = {}) {
    afterLogin = null
    dialog.value = { type, ...props }
  }

  function close() {
    afterLogin = null
    dialog.value = null
  }

  function requireUser(action) {
    if (user.value) {
      action()
      return
    }
    show('auth')
    afterLogin = action
  }

  function publish(kind = 'lost') {
    requireUser(() => show('publish', { kind }))
  }

  function handleError(error) {
    if (error.status === 401 && user.value) {
      user.value = null
      unread.value = 0
      show('auth')
      tell('登录已失效，请重新登录')
    }
  }

  async function syncNotifications() {
    if (!user.value) return
    const sessionId = user.value.id
    try {
      const notifications = await api('/notifications?page_size=1')
      if (user.value?.id === sessionId) unread.value = notifications.unread
    } catch (error) {
      if (user.value?.id === sessionId) handleError(error)
    }
  }

  async function loadCatalog() {
    catalog.value = await api('/catalog')
  }

  async function touchSession() {
    if (!user.value || document.visibilityState !== 'visible') return
    const accountId = user.value.id
    try {
      const account = await api('/auth/me')
      if (!account && user.value?.id === accountId) handleError({ status: 401 })
      if (account && user.value?.id === accountId) user.value = account
    } catch {
      // A temporary connection error should leave the current view available.
    }
  }

  async function init() {
    await Promise.allSettled([
      api('/health').then(status => { demo.value = status.demo }),
      api('/auth/me').then(account => { user.value = account; return syncNotifications() }),
      loadCatalog(),
    ])
    ready.value = true
  }

  function signedIn(account) {
    const action = afterLogin
    user.value = account
    close()
    change.value++
    syncNotifications()
    tell(`欢迎，${account.name}`)
    action?.()
  }

  async function signOut() {
    await api('/auth/logout', { method: 'POST' })
    user.value = null
    unread.value = 0
    close()
    router.push('/')
    change.value++
    tell('已退出登录')
  }

  function refresh(message) {
    if (message) tell(message)
    change.value++
    syncNotifications()
  }

  const campus = {
    user, ready, demo, catalog, unread, change, itemLayout, dialog, toast, canReview,
    init, loadCatalog, signedIn, signOut, show, close, requireUser, publish, refresh, tell, handleError, syncNotifications, touchSession,
  }
  provide(campusKey, campus)
  return campus
}

export function useCampus() {
  return inject(campusKey)
}
