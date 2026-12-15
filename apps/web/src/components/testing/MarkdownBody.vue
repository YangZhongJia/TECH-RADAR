<script setup lang="ts">
import { computed } from 'vue'
import InlineMarkdown from '@/components/InlineMarkdown.vue'

/**
 * Same tiny Markdown subset IntelligenceDetailView uses: h2/h3 headings,
 * paragraphs, and dash/star bullets. Inline links and code go through
 * InlineMarkdown, so no second parser or HTML injection path exists.
 */
interface Block {
  kind: 'h2' | 'h3' | 'p' | 'ul'
  text?: string
  items?: string[]
}

const props = defineProps<{ text: string | null | undefined }>()

const blocks = computed<Block[]>(() => {
  const raw = props.text
  if (!raw) return []
  const result: Block[] = []
  let bullets: string[] = []
  const flush = () => {
    if (bullets.length) {
      result.push({ kind: 'ul', items: bullets })
      bullets = []
    }
  }
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim()
    if (!trimmed) {
      flush()
      continue
    }
    const heading = trimmed.match(/^(#{2,3})\s+(.+)$/)
    if (heading) {
      flush()
      result.push({ kind: heading[1].length === 3 ? 'h3' : 'h2', text: heading[2] })
      continue
    }
    const bullet = trimmed.match(/^[-*]\s+(.+)$/)
    if (bullet) {
      bullets.push(bullet[1])
      continue
    }
    flush()
    result.push({ kind: 'p', text: trimmed })
  }
  flush()
  return result
})
</script>

<template>
  <div class="testing-prose">
    <template v-for="(block, index) in blocks" :key="index">
      <h3 v-if="block.kind === 'h3'"><InlineMarkdown :text="block.text ?? ''" /></h3>
      <h2 v-else-if="block.kind === 'h2'"><InlineMarkdown :text="block.text ?? ''" /></h2>
      <ul v-else-if="block.kind === 'ul'">
        <li v-for="(item, itemIndex) in block.items" :key="itemIndex"><InlineMarkdown :text="item" /></li>
      </ul>
      <p v-else><InlineMarkdown :text="block.text ?? ''" /></p>
    </template>
  </div>
</template>

<style scoped>
.testing-prose {
  display: grid;
  gap: 8px;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.75;
}

.testing-prose h2 {
  margin: 16px 0 0;
  color: var(--fg);
  font-size: 16px;
  font-weight: 650;
}

.testing-prose h3 {
  margin: 12px 0 0;
  color: var(--fg);
  font-size: 14px;
  font-weight: 620;
}

.testing-prose p {
  margin: 0;
}

.testing-prose ul {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 4px;
}
</style>
