<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const active = computed(() => route.path)

const menu = [
  { path: '/', label: '首页', icon: 'HomeFilled' },
  { path: '/lost', label: '寻物启事', icon: 'Search' },
  { path: '/found', label: '失物招领', icon: 'Box' },
  { path: '/claims', label: '我的认领', icon: 'Tickets' }
]

const go = (path) => router.push(path)
</script>

<template>
  <el-container class="shell">
    <el-aside width="212px" class="aside">
      <div class="brand">
        <div class="brand-mark">失</div>
        <div class="brand-text">
          <strong>校园失物招领</strong>
          <span>Campus Lost &amp; Found</span>
        </div>
      </div>

      <el-menu :default-active="active" class="menu" @select="go">
        <el-menu-item v-for="item in menu" :key="item.path" :index="item.path">
          {{ item.label }}
        </el-menu-item>
      </el-menu>

      <div class="aside-footer">v0.1.0 · 阶段 02 骨架</div>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="header-title">{{ route.meta?.title ?? '首页' }}</div>
        <div class="header-right">
          <el-tag type="info" effect="plain" size="small">开发环境</el-tag>
        </div>
      </el-header>

      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.shell {
  height: 100vh;
}

.aside {
  display: flex;
  flex-direction: column;
  background: #1f2d3d;
  color: #c8d3e0;
  border-right: 1px solid #16212c;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px 14px;
}

.brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: #409eff;
  color: #fff;
  font-weight: 700;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}

.brand-text strong {
  color: #fff;
  font-size: 14px;
}

.brand-text span {
  font-size: 11px;
  color: #8fa3b8;
}

.menu {
  border-right: none;
  background: transparent;
  flex: 1;
}

:deep(.el-menu-item) {
  color: #c8d3e0;
}

:deep(.el-menu-item:hover) {
  background: #2a3a4d;
}

:deep(.el-menu-item.is-active) {
  background: #2a3a4d;
  color: #fff;
}

.aside-footer {
  padding: 12px 16px;
  font-size: 11px;
  color: #7d90a5;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #e6e8eb;
}

.header-title {
  font-size: 15px;
  font-weight: 600;
  color: #1f2d3d;
}

.main {
  background: #f5f7fa;
}
</style>
