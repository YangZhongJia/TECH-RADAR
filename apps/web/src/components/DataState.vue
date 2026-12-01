<script setup lang="ts">
defineProps<{
  state: 'loading' | 'empty' | 'error' | 'success'
  title?: string
  message?: string
}>()
</script>

<template>
  <div v-if="state === 'loading'" class="state" aria-live="polite">
    <span class="skeleton" style="width: 180px; height: 12px"></span>
    <span class="skeleton" style="width: 240px; height: 12px"></span>
    <span class="skeleton" style="width: 140px; height: 12px"></span>
    <span style="margin-top: 6px">正在读取真实采集数据…</span>
  </div>
  <div v-else-if="state === 'error'" class="state error" role="alert">
    <strong>{{ title || '加载失败' }}</strong>
    <span>{{ message || '请稍后重试，或检查 API 服务是否运行。' }}</span>
  </div>
  <div v-else-if="state === 'empty'" class="state">
    <strong>{{ title || '暂无数据' }}</strong>
    <span>{{ message || '本平台不会展示虚构数字，等待采集任务完成后再来查看。' }}</span>
  </div>
  <div v-else class="state" style="display: none"></div>
</template>
