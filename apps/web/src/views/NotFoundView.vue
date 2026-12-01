<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="page">
    <div class="panel">
      <div class="state">
        <strong style="font-family: var(--font-mono); font-size: 44px; letter-spacing: 0.06em">404</strong>
        <strong>页面不存在</strong>
        <span>你访问的地址可能已变更，或该情报尚未审核发布。</span>
        <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 10px">
          <RouterLink class="btn btn-primary btn-sm" to="/">返回首页</RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/projects">浏览 GitHub 项目</RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
