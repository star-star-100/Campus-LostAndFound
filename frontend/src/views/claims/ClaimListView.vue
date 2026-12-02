<script setup>
// 阶段 06 实现：我的认领列表 + 状态进度 + 取消
</script>

<template>
  <el-card shadow="never">
    <el-empty description="认领进度页面将在阶段 06 实现" />
    <p class="note">
      依赖：阶段 04 的 <code>GET /api/claims/mine</code>、<code>POST /api/claims/{id}/cancel</code>。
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
