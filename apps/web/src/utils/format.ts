import { localeSignal, t } from '@/utils/i18n'

const numberFormatter = new Intl.NumberFormat()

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
  return new Intl.DateTimeFormat(localeSignal.value, {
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
  return new Intl.DateTimeFormat(localeSignal.value, { timeZone: 'Asia/Shanghai', month: 'long', day: 'numeric' }).format(date)
}

export function relativeTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const diff = Date.now() - date.getTime()
  const minutes = Math.round(diff / 60000)
  if (minutes < 1) return t('time.justNow')
  if (minutes < 60) return `${minutes} ${t('time.minutesAgo')}`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} ${t('time.hoursAgo')}`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days} ${t('time.daysAgo')}`
  return formatDate(value)
}

const windowKeys: Record<string, string> = {
  '24h': 'window.24h',
  '7d': 'window.7d',
  '30d': 'window.30d',
  '90d': 'window.90d',
  weekly: 'window.weekly',
  attention: 'window.attention',
  observation: 'window.observation',
}

export function shortWindow(window: string | null | undefined): string {
  if (!window) return t('window.unknown')
  const key = windowKeys[window]
  return key ? t(key) : window
}

const categoryKeys: Record<string, string> = {
  ai: 'category.ai',
  ai_agent: 'category.ai_agent',
  llm: 'category.llm',
  developer_tools: 'category.developer_tools',
  testing: 'category.testing',
  product_design: 'category.product_design',
  documentation: 'category.documentation',
  security: 'category.security',
  infrastructure: 'category.infrastructure',
  research: 'category.research',
}

export function categoryName(key: string | null | undefined): string {
  if (!key) return t('category.none')
  const messageKey = categoryKeys[key]
  return messageKey ? t(messageKey) : key
}

const recommendationKeys: Record<string, string> = {
  worth_trying: 'rec.worth_trying',
  worth_exploring: 'rec.worth_exploring',
  worth_saving: 'rec.worth_saving',
  for_reference: 'rec.for_reference',
  needs_review: 'rec.needs_review',
}

export function recommendationLabel(key: string | null | undefined): string {
  if (!key) return t('common.unlabeled')
  const messageKey = recommendationKeys[key]
  return messageKey ? t(messageKey) : key
}

export function initials(name: string): string {
  const cleaned = name.replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '')
  return cleaned.slice(0, 2).toUpperCase() || 'TR'
}
