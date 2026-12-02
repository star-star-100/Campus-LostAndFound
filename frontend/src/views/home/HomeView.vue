<script setup>
import { onMounted, ref } from 'vue'

import { getHealth, listCategories, listLocations } from '@/api/dictionary'

const loading = ref(false)
const error = ref(null)
const health = ref(null)
const categories = ref([])
const locations = ref([])

async function load() {
  loading.value = true
  error.value = null
  try {
    const [h, c, l] = await Promise.all([getHealth(), listCategories(), listLocations()])
    health.value = h.data
    categories.value = c.data
    locations.value = l.data
  } catch (e) {
    error.value = e
    health.value = null
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div v-loading="loading" class="page">
    <el-alert
      v-if="error"
      type="error"
      :closable="false"
      show-icon
      title="无法连接后端服务"
      class="mb"
    >
      <template #default>
        <p>{{ error.message }}</p>
        <p class="hint">
          请确认 FastAPI 已启动（<code>backend&gt; uvicorn app.main:app --reload --port 8000</code>），
          且 MySQL80 服务正在运行。
        </p>
        <el-button size="small" @click="load">重试</el-button>
      </template>
    </el-alert>

    <template v-else-if="health">
      <el-row :gutter="16" class="mb">
        <el-col :span="8">
          <el-card shadow="never">
            <div class="stat-label">服务状态</div>
            <div class="stat-value">
              <el-tag :type="health.status === 'ok' ? 'success' : 'warning'">
                {{ health.status }}
              </el-tag>
            </div>
            <div class="stat-sub">env: {{ health.env }} · v{{ health.version }}</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="never">
            <div class="stat-label">MySQL</div>
            <div class="stat-value">
              <el-tag :type="health.database.connected ? 'success' : 'danger'">
                {{ health.database.connected ? '已连接' : '断开' }}
              </el-tag>
            </div>
            <div class="stat-sub">{{ health.database.version }}</div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card shadow="never">
            <div class="stat-label">基础数据</div>
            <div class="stat-value">{{ categories.length }} 分类 / {{ locations.length }} 地点</div>
            <div class="stat-sub">来自 MySQL 真实数据</div>
          </el-card>
        </el-col>
      </el-row>

      <el-card shadow="never" class="mb">
        <template #header>
          <span>分类字典（验证链路：Electron → Vue → FastAPI → MySQL）</span>
        </template>
        <el-space wrap>
          <el-tag v-for="c in categories" :key="c.id" effect="plain">
            {{ c.name }}
          </el-tag>
        </el-space>
        <el-divider />
        <el-space wrap>
          <el-tag v-for="l in locations" :key="l.id" type="info" effect="plain">
            {{ l.name }}
          </el-tag>
        </el-space>
      </el-card>

      <el-card shadow="never">
        <template #header><span>后续里程碑</span></template>
        <el-timeline>
          <el-timeline-item timestamp="阶段 03" placement="top">
            <strong>数据库</strong>：P0 表结构、Alembic 迁移、触发器/存储过程/函数
          </el-timeline-item>
          <el-timeline-item timestamp="阶段 04" placement="top">
            <strong>后端</strong>：注册登录、寻物/招领 CRUD、认领审核与交接事务
          </el-timeline-item>
          <el-timeline-item timestamp="阶段 05-06" placement="top">
            <strong>前端</strong>：列表、详情、发布、认领、后台工作区
          </el-timeline-item>
          <el-timeline-item timestamp="阶段 07 / 10" placement="top">
            <strong>桌面</strong>：Electron 安全桥接与安装包
          </el-timeline-item>
        </el-timeline>
      </el-card>
    </template>
  </div>
</template>

<style scoped>
.page {
  min-height: 240px;
}

.mb {
  margin-bottom: 16px;
}

.hint {
  margin: 6px 0 10px;
  font-size: 12px;
  color: #606266;
}

.stat-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.stat-value {
  font-size: 20px;
  font-weight: 600;
  color: #1f2d3d;
}

.stat-sub {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}
</style>
