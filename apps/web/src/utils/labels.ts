/**
 * Translators for display strings the API ships in Chinese: ranking names,
 * metric labels/windows and daily-report section titles. Keys are stable API
 * enums, so the mapping lives on the client; an unknown value falls back to the
 * server string instead of disappearing.
 */
import { t } from '@/utils/i18n'
import { formatDayMonth } from '@/utils/format'

const rankingKeys: Record<string, string> = {
  github_24h: 'rank.github24h',
  github_weekly: 'rank.githubWeekly',
  github_rising: 'rank.githubRising',
  github_stars: 'rank.githubStars',
  agent_attention: 'rank.agentAttention',
  model_observation: 'rank.modelObservation',
}

const metricKeys: Record<string, string> = {
  已收录项目: 'm.projects',
  '近 30 天新收录': 'm.new30',
  '今日 Star 增量': 'm.starDelta',
  模型收录: 'm.models',
  'Agent 收录': 'm.agents',
}

const windowKeys: Record<string, string> = {
  全量: 'w.all',
  '30 天': 'w.d30',
  '24 小时快照差': 'w.snapshot',
}

const sectionKeys: Record<string, string> = {
  discussion: 'sec.discussion',
  paper: 'sec.paper',
  project: 'sec.project',
  ai_news: 'sec.aiNews',
}

function translate(map: Record<string, string>, value: string): string {
  const key = map[value]
  if (!key) return value
  const text = t(key)
  return text === key ? value : text
}

export function rankingName(key: string, fallback: string): string {
  const messageKey = rankingKeys[key]
  if (!messageKey) return fallback
  const text = t(messageKey)
  return text === messageKey ? fallback : text
}

export function metricLabel(label: string): string {
  return translate(metricKeys, label)
}

export function metricWindow(window: string): string {
  return translate(windowKeys, window)
}

export function sectionTitle(sectionKey: string, fallback: string): string {
  const key = sectionKeys[sectionKey]
  if (!key) return fallback
  const text = t(key)
  return text === key ? fallback : text
}

/** Daily report titles ship as "12月1日 · 技术日报"; rebuild them in the active locale. */
export function reportHeading(reportDate: string | null | undefined, fallback: string): string {
  const day = formatDayMonth(reportDate)
  if (day === '—') return fallback
  return `${day} · ${t('daily.reportHeading')}`
}

/** The API intro is a fixed Chinese template; rebuild it so it follows the locale. */
export function reportIntro(reportDate: string | null | undefined, partial: unknown, fallback: string): string {
  const day = reportDate ?? ''
  if (!day) return fallback
  return t(partial === true ? 'daily.introPartial' : 'daily.introFull').replace('{date}', day)
}
