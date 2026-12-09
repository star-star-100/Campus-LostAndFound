import { createApp } from 'vue'
import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'
import App from './App.vue'
import BoardView from './views/BoardView.vue'
import './style.css'

const ActivityView = () => import('./views/ActivityView.vue')
const ManagementView = () => import('./views/ManagementView.vue')
const web = import.meta.env.MODE === 'web'

const router = createRouter({
  history: web ? createWebHistory() : createWebHashHistory(),
  routes: [
    { path: '/', name: 'board', component: BoardView, meta: { title: '失物大厅' } },
    { path: '/lost', name: 'lost', component: BoardView, meta: { title: '寻物启事', kind: 'lost' } },
    { path: '/found', name: 'found', component: BoardView, meta: { title: '失物招领', kind: 'found' } },
    { path: '/my-items', name: 'my-items', component: BoardView, meta: { title: '我的发布', mine: true, login: true } },
    { path: '/favorites', name: 'favorites', component: BoardView, meta: { title: '我的收藏', favorites: true, login: true } },
    { path: '/my-claims', name: 'my-claims', component: ActivityView, meta: { title: '我的认领', login: true } },
    { path: '/matches', name: 'matches', component: ActivityView, meta: { title: '匹配线索', login: true } },
    { path: '/notifications', name: 'notifications', component: ActivityView, meta: { title: '消息通知', login: true } },
    { path: '/management', name: 'management', component: ManagementView, meta: { title: '工作台', staff: true } },
    web
      ? { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('./views/NotFoundView.vue') }
      : { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

function mount() {
  createApp(App).use(router).mount('#app')
}

if (web) import('./web.css').then(mount)
else mount()
