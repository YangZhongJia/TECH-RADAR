const numberFormatter = new Intl.NumberFormat('zh-CN')

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return numberFormatter.format(value)
}

export function formatCompact(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const abs = Math.abs(value)
  if (abs >= 1_000_000) return `${(value / 1_000_000).toFixed(abs >= 10_000_000 ? 0 : 1)}M`
  if (abs >= 1_000) return `${(value / 1_000).toFixed(abs >= 10_000 ? 0 : 1)}k`
  return String(value)
}

export function formatDelta(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) return '0'
  const sign = value > 0 ? '↑' : '↓'
  return `${sign} ${formatCompact(Math.abs(value))}`
}

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    ...(withTime ? { hour: '2-digit', minute: '2-digit', hour12: false } : {}),
  }).format(date)
}

export function formatDayMonth(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', month: 'long', day: 'numeric' }).format(date)
}

export function relativeTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const diff = Date.now() - date.getTime()
  const minutes = Math.round(diff / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days} 天前`
  return formatDate(value)
}

export function shortWindow(window: string | null | undefined): string {
  if (!window) return '未标注'
  const map: Record<string, string> = {
    '24h': '24 小时',
    '7d': '7 天',
    '30d': '30 天',
    '90d': '90 天',
    weekly: '7 天',
    attention: '社区关注度',
    observation: '观察指数',
  }
  return map[window] ?? window
}

export const categoryNames: Record<string, string> = {
  ai: 'AI',
  ai_agent: 'AI Agent',
  llm: '大模型',
  developer_tools: '开发工具',
  testing: '软件测试',
  product_design: '产品设计',
  documentation: '技术文档',
  security: '安全',
  infrastructure: '基础设施',
  research: '研究论文',
}

export function categoryName(key: string | null | undefined): string {
  if (!key) return '未分类'
  return categoryNames[key] ?? key
}

export const recommendationLabels: Record<string, string> = {
  worth_trying: '值得尝试',
  worth_exploring: '值得研究',
  worth_saving: '值得收藏',
  for_reference: '仅供了解',
  needs_review: '证据不足',
}

export function initials(name: string): string {
  const cleaned = name.replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '')
  return cleaned.slice(0, 2).toUpperCase() || 'TR'
}
