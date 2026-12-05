<script setup lang="ts">
/**
 * Vendor logo for the plans board.
 *
 * The files under /vendor-icons are the vendors' own favicons, downloaded at
 * build time and served from our origin: the deploy target has no route to
 * third-party icon CDNs, and hot-linking a logo would break the moment a
 * vendor moves it. Vendors that publish no usable icon fall back to a neutral
 * monogram rather than an invented mark.
 */
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{ vendorId: string; name: string; size?: number }>(),
  { size: 26 },
)

// Which file each vendor actually shipped, as recorded when they were fetched.
const ICON_FILE: Record<string, string> = {
  cursor: 'cursor.png',
  claude: 'claude.svg',
  codex: 'codex.svg',
  copilot: 'copilot.ico',
  devin_desktop: 'devin_desktop.svg',
  kiro: 'kiro.ico',
  jetbrains_ai: 'jetbrains_ai.ico',
  gemini_code_assist: 'gemini_code_assist.png',
  antigravity: 'antigravity.svg',
  zed: 'zed.png',
  cline: 'cline.png',
  opencode: 'opencode.svg',
  zhipu_glm: 'zhipu_glm.ico',
  zai_glm: 'zai_glm.svg',
  kimi_code: 'kimi_code.ico',
  minimax_token: 'minimax_token.ico',
  volcengine_ark: 'volcengine_ark.png',
  tencent_coding: 'tencent_coding.ico',
  baidu_qianfan: 'baidu_qianfan.png',
  baidu_comate: 'baidu_comate.png',
  aliyun_bailian: 'aliyun_bailian.png',
  stepfun: 'stepfun.svg',
  codebuddy_cn: 'codebuddy_cn.png',
  qoder_cn: 'qoder_cn.svg',
  trae_intl: 'trae_intl.png',
  augment: 'augment.svg',
  warp: 'warp.png',
  factory: 'factory.svg',
}

const failed = ref(false)
watch(
  () => props.vendorId,
  () => {
    failed.value = false
  },
)

const src = computed(() => {
  const file = ICON_FILE[props.vendorId]
  return file ? `/vendor-icons/${file}` : null
})

const boxStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  fontSize: `${Math.max(9, Math.round(props.size * 0.4))}px`,
}))

// Only used when a vendor ships no icon at all.
const fallbackLabel = computed(
  () =>
    props.name
      .replace(/[（(].*?[)）]/g, '')
      .split(/[\s/]+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0]?.toUpperCase() ?? '')
      .join(''),
)
</script>

<template>
  <span class="vendor-logo" :style="boxStyle" :title="name">
    <img
      v-if="src && !failed"
      :src="src"
      :alt="`${name} logo`"
      width="26"
      height="26"
      loading="lazy"
      decoding="async"
      @error="failed = true"
    />
    <span v-else class="vendor-logo-fallback">{{ fallbackLabel }}</span>
  </span>
</template>

<style scoped>
.vendor-logo {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  border-radius: 6px;
  overflow: hidden;
  /* A light tile in both themes. Most vendor marks are dark artwork, and a
     dark tile made them disappear; the hairline keeps the tile's edge visible
     on a dark page, and the few light-on-light marks get a dark fill at the
     source instead. */
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--border) 80%, transparent);
  background: #f4f6fa;
}

.vendor-logo img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}

.vendor-logo-fallback {
  font-weight: 700;
  color: var(--muted);
  letter-spacing: -0.02em;
  line-height: 1;
  user-select: none;
}
</style>
