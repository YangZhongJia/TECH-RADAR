<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ text: string }>()

interface Part {
  kind: 'text' | 'link'
  text: string
  href?: string
}

/** Renders a very small Markdown subset: [label](url) links plus `code` spans. No HTML. */
const parts = computed<Part[]>(() => {
  const out: Part[] = []
  const pattern = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|`([^`]+)`/g
  let last = 0
  for (const match of props.text.matchAll(pattern)) {
    const index = match.index ?? 0
    if (index > last) out.push({ kind: 'text', text: props.text.slice(last, index) })
    if (match[1] && match[2]) out.push({ kind: 'link', text: match[1], href: match[2] })
    else if (match[3]) out.push({ kind: 'text', text: match[3] })
    last = index + match[0].length
  }
  if (last < props.text.length) out.push({ kind: 'text', text: props.text.slice(last) })
  return out
})
</script>

<template>
  <template v-for="(part, index) in parts" :key="index">
    <a v-if="part.kind === 'link'" :href="part.href" target="_blank" rel="noopener noreferrer" class="inline-link">{{ part.text }} ↗</a>
    <template v-else>{{ part.text }}</template>
  </template>
</template>
