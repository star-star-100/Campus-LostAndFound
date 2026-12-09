<script setup>
import { SearchX } from '@lucide/vue'
</script>

<template>
  <section class="empty-state">
    <span class="empty-icon"><SearchX :size="25" aria-hidden="true" /></span>
    <h1>找不到这个页面</h1>
    <p>请检查地址，或回到大厅查找物品。</p>
    <RouterLink class="button primary" to="/">返回失物大厅</RouterLink>
  </section>
</template>
