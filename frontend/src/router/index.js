import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'

import DesktopLayout from '@/layouts/DesktopLayout.vue'

const isDesktop = (import.meta.env.VITE_TARGET ?? 'desktop') === 'desktop'

const router = createRouter({
  // 桌面端用 Hash：file:// 下没有服务端回退
  // Web 端用 History：配合 Nginx try_files
  history: isDesktop ? createWebHashHistory() : createWebHistory(),
  routes: [
    {
      path: '/',
      component: DesktopLayout,
      children: [
        { path: '', name: 'home', component: () => import('@/views/home/HomeView.vue'), meta: { title: '首页' } },
        { path: 'lost', name: 'lost', component: () => import('@/views/lost/LostListView.vue'), meta: { title: '寻物启事' } },
        { path: 'found', name: 'found', component: () => import('@/views/found/FoundListView.vue'), meta: { title: '失物招领' } },
        { path: 'claims', name: 'claims', component: () => import('@/views/claims/ClaimListView.vue'), meta: { title: '我的认领' } }
      ]
    },
    { path: '/:pathMatch(.*)*', redirect: '/' }
  ]
})

router.afterEach((to) => {
  const title = to.meta?.title
  document.title = title ? `${title} · 校园失物招领` : '校园失物招领'
})

export default router
