/** Site topic keys -> message keys. Mirrors the backend SITE_TOPICS taxonomy. */
import { t } from '@/utils/i18n'

export const topicKeys: Record<string, string> = {
  ai: 'topic.ai',
  'agent-rag': 'topic.agent-rag',
  'developer-tools': 'topic.developer-tools',
  mobile: 'topic.mobile',
  'self-hosted': 'topic.self-hosted',
  'data-engineering': 'topic.data-engineering',
  frontend: 'topic.frontend',
  security: 'topic.security',
  backend: 'topic.backend',
  testing: 'topic.testing',
  ops: 'topic.ops',
  database: 'topic.database',
  docs: 'topic.docs',
  'design-ui': 'topic.design-ui',
  multimedia: 'topic.multimedia',
  'system-runtime': 'topic.system-runtime',
}

export function topicLabel(keys: string[] | null | undefined, fallback = 'topic.developer-tools'): string {
  const key = (keys ?? [])[0]
  return key ? (topicKeys[key] ? t(topicKeys[key]) : key) : t(fallback)
}

export function topicName(key: string): string {
  const messageKey = topicKeys[key]
  return messageKey ? t(messageKey) : key
}

export function topicDescription(key: string, fallback: string | null | undefined): string {
  const k = topicKeys[key]
  if (!k) return fallback ?? ''
  const messageKey = `topicDesc.${key}`
  const text = t(messageKey)
  return text === messageKey ? (fallback ?? '') : text
}
