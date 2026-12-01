/** Site topic keys -> Chinese labels. Mirrors the backend SITE_TOPICS taxonomy. */
export const topicLabels: Record<string, string> = {
  ai: 'AI 工具',
  'agent-rag': 'Agent/RAG',
  'developer-tools': '开发工具',
  mobile: '移动端',
  'self-hosted': '自托管',
  'data-engineering': '数据工程',
  frontend: '前端',
  security: '安全',
  backend: '后端',
  testing: '测试/质量',
  ops: '运维',
  database: '数据库',
  docs: '文档/知识库',
  'design-ui': '设计/UI',
  multimedia: '多媒体',
  'system-runtime': '系统/Runtime',
}

export function topicLabel(keys: string[] | null | undefined, fallback = '开发工具'): string {
  const key = (keys ?? [])[0]
  return key ? (topicLabels[key] ?? key) : fallback
}

export function topicName(key: string): string {
  return topicLabels[key] ?? key
}
