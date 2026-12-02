<script setup>
// 阶段 06 实现：卡片浏览 + 筛选 + 详情 + 认领入口
</script>

<template>
  <el-card shadow="never">
    <el-empty description="失物招领列表将在阶段 06 实现" />
    <p class="note">
      依赖：阶段 04 的 <code>GET /api/found</code> 与 <code>GET /api/found/{id}</code>。
    </p>
  </el-card>
</template>

<style scoped>
.note {
  text-align: center;
  font-size: 12px;
  color: #909399;
}
</style>
