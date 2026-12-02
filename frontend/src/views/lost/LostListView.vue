<script setup>
// 阶段 06 实现：列表 + 关键词/分类/地点/时间筛选 + 分页
</script>

<template>
  <el-card shadow="never">
    <el-empty description="寻物启事列表将在阶段 06 实现" />
    <p class="note">
      依赖：阶段 04 的 <code>GET /api/lost</code>（关键词、分类、地点、时间筛选 + 分页）。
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
