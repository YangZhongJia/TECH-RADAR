<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { adminApi, ApiError } from '@/api/client'
import type { AdminOverviewData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber, relativeTime } from '@/utils/format'

interface AuditEntry {
  id: string
  action: string
  target_type: string
  target_id: string
  reason: string | null
  actor: string
  created_at: string
}

interface MetricItem {
  label: string
  value: string
  note: string
  compact?: boolean
}

const loading = ref(true)
const error = ref<string | null>(null)
const data = ref<AdminOverviewData | null>(null)

const auditLoading = ref(true)
const auditError = ref<string | null>(null)
const audit = ref<AuditEntry[]>([])

const metrics = computed<MetricItem[]>(() => {
  const d = data.value
  if (!d) return []
  return [
    { label: '待审核', value: formatNumber(d.pending_review), note: '待处理情报条目' },
    { label: '已发布情报', value: formatNumber(d.published_intelligence), note: '前台可见内容' },
    { label: 'GitHub 项目', value: formatNumber(d.projects), note: '已收录项目' },
    { label: 'AI Agent', value: formatNumber(d.agents), note: '已收录 Agent' },
    { label: '大模型', value: formatNumber(d.models), note: '已收录模型' },
    { label: '日报', value: formatNumber(d.reports), note: '累计草稿与发布' },
    { label: '异常数据源', value: formatNumber(d.sources_degraded), note: 'status = degraded' },
    {
      label: '最近成功采集',
      value: d.last_success_at ? formatDate(d.last_success_at, true) : '—',
      note: d.last_success_at ? relativeTime(d.last_success_at) : '暂无成功记录',
      compact: true,
    },
  ]
})

const quickLinks = [
  { to: '/admin/review', label: '审核队列', desc: '编辑、通过或驳回待审核情报' },
  { to: '/admin/sources', label: '数据源', desc: '查看采集健康度并触发手动采集' },
  { to: '/admin/tasks', label: '采集任务', desc: '核对请求量与写入结果' },
  { to: '/admin/reports', label: '每日日报', desc: '生成草稿并发布给前台' },
]

const actionLabels: Record<string, string> = {
  edit: '编辑',
  approve: '通过',
  reject: '驳回',
  archive: '归档',
  toggle: '切换数据源',
  run: '手动采集',
  build: '生成日报',
  publish: '发布日报',
}

const targetLabels: Record<string, string> = {
  intelligence: '情报',
  source: '数据源',
  report: '日报',
}

function actionLabel(action: string): string {
  return actionLabels[action] ?? action
}

function targetLabel(entry: AuditEntry): string {
  const type = targetLabels[entry.target_type] ?? entry.target_type
  return `${type} · ${entry.target_id.slice(0, 8)}`
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.overview()
    data.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载运营概览失败'
  } finally {
    loading.value = false
  }
}

async function loadAudit() {
  auditLoading.value = true
  auditError.value = null
  try {
    const res = await adminApi.audit()
    audit.value = res.data.slice(0, 10)
  } catch (err) {
    auditError.value = err instanceof ApiError ? err.message : '加载审核日志失败'
  } finally {
    auditLoading.value = false
  }
}

onMounted(() => {
  load()
  loadAudit()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">运营概览</h1>
        <p class="page-sub">审核、采集与日报的实时状态。所有数字直接来自后台数据库。</p>
      </div>
      <RouterLink class="btn btn-primary btn-sm" to="/admin/review">前往审核队列</RouterLink>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <section class="metric-strip admin-metrics" aria-label="后台核心指标">
        <article v-for="metric in metrics" :key="metric.label" class="metric">
          <div style="min-width: 0">
            <div class="metric-value" :style="metric.compact ? 'font-size: 14px' : undefined">{{ metric.value }}</div>
            <div class="metric-label">{{ metric.label }}</div>
            <div class="metric-window">{{ metric.note }}</div>
          </div>
        </article>
      </section>

      <section class="quick-grid" aria-label="快捷入口">
        <RouterLink v-for="link in quickLinks" :key="link.to" :to="link.to" class="quick-link">
          <strong>{{ link.label }}</strong>
          <span>{{ link.desc }}</span>
        </RouterLink>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">最近审核日志</h2>
          <span class="panel-more">最近 10 条</span>
        </div>

        <div class="panel-body">
          <DataState v-if="auditLoading" state="loading" />
          <DataState v-else-if="auditError" state="error" :message="auditError" />
          <DataState v-else-if="!audit.length" state="empty" title="暂无审核日志" message="后台的编辑、发布与采集操作会记录在这里。" />
          <div v-else class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>操作</th>
                  <th>对象</th>
                  <th>操作者</th>
                  <th>原因</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="entry in audit" :key="entry.id">
                  <td class="nowrap">{{ formatDate(entry.created_at, true) }}</td>
                  <td><span class="chip accent">{{ actionLabel(entry.action) }}</span></td>
                  <td class="mono">{{ targetLabel(entry) }}</td>
                  <td>{{ entry.actor }}</td>
                  <td class="reason">{{ entry.reason ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.admin-metrics {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--gap);
  margin-top: var(--gap);
}

.quick-link {
  display: grid;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: linear-gradient(160deg, var(--surface-2), var(--surface));
  transition: border-color 0.16s ease;
}

.quick-link:hover {
  border-color: var(--border-strong);
}

.quick-link strong {
  font-size: 13.5px;
  font-weight: 600;
}

.quick-link span {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.nowrap {
  white-space: nowrap;
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}

.reason {
  color: var(--muted);
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 1100px) {
  .admin-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .admin-metrics {
    grid-template-columns: minmax(0, 1fr);
  }

  .quick-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
