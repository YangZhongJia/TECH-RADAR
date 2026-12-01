# TECH RADAR 技术详细设计说明书

> 文档版本：1.0\
> 适用阶段：MVP\
> 目标：将产品需求、系统架构和开发计划落实为可执行的工程约束，供 Codex
> 按模块实施。

## 1. 技术目标与边界

构建面向程序员、测试工程师和 AI
开发者的公开技术情报网站。系统自动采集全球公开技术信息，以中文进行摘要、分类和分析；AI
生成的内容进入后台审核，审核通过后才公开发布。

MVP 必须完成： 1. GitHub 项目采集、去重、规范化和历史指标保存。 2.
Hugging Face、Hacker News、arXiv 具备可插拔数据源适配器，按阶段启用。 3.
项目详情、分类列表、趋势榜单、AI Agent 目录、模型信息和每日情报页面。 4.
AI 分析异步执行，输出结构化草稿和证据来源。 5.
管理后台支持审核、修改、发布、驳回和审计记录。 6.
定时采集、失败重试、任务状态查看和基础运行监控。 7. Docker Compose
一键启动，提供初始化、迁移、备份和恢复说明。

暂不实现用户社区、评论、付费订阅、未经审核自动发布、跨 benchmark
的伪综合排名、绕过访问限制的数据抓取、微服务拆分和 Kubernetes。

工程原则：模块化单体；API 优先；数据可追溯；采集与任务幂等；外部请求和
AI 调用异步化；排名可解释；人工审核把关；密钥仅保留在服务端。

## 2. 技术栈与版本策略

  层次        技术                         用途
  ----------- ---------------------------- ---------------------
  前端        Vue 3、TypeScript、Vite      页面与交互
  UI          Tailwind CSS                 深色科技情报站
  图表        ECharts                      趋势和榜单
  后端        Python 3.12、FastAPI         REST API
  ORM/迁移    SQLAlchemy 2、Alembic        数据模型和迁移
  数据库      PostgreSQL 16+               业务数据和快照
  缓存/队列   Redis 7+                     缓存、Celery broker
  后台任务    Celery、Celery Beat          采集、AI 分析、排名
  HTTP        httpx                        外部 API
  校验        Pydantic 2                   DTO 和配置
  测试        Pytest、Vitest、Playwright   后端、前端、E2E
  部署        Docker Compose、Nginx        MVP 部署

依赖必须锁定稳定版本；不要使用生产环境 `latest` 标签。Python 使用
`pyproject.toml` 和锁文件，前端提交 lockfile。

## 3. 仓库结构

``` text
tech-radar/
├── apps/
│   ├── api/
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── core/              # 配置、日志、安全、异常
│   │   │   ├── db/                # session、base
│   │   │   ├── models/            # SQLAlchemy 模型
│   │   │   ├── schemas/           # Pydantic DTO
│   │   │   ├── api/v1/            # 路由
│   │   │   ├── services/          # 业务编排
│   │   │   ├── repositories/      # 数据访问
│   │   │   ├── collectors/        # 数据源适配器
│   │   │   ├── ranking/           # 排名算法
│   │   │   ├── ai/                # LLM 客户端和提示词
│   │   │   └── tasks/             # Celery tasks
│   │   ├── alembic/
│   │   ├── tests/
│   │   └── pyproject.toml
│   └── web/
│       ├── src/
│       │   ├── api/ components/ layouts/ router/ stores/
│       │   ├── types/ utils/ views/ assets/
│       └── package.json
├── deploy/nginx/
├── docs/
├── docker-compose.yml
├── .env.example
├── Makefile
└── README.md
```

分层约束： - `api/v1` 只负责 HTTP、鉴权、schema 和调用
service，不承载复杂 SQL。 - `services` 负责业务流程和事务边界。 -
`repositories` 封装数据访问。 - `collectors` 负责外部 API
获取和字段映射，不负责发布。 - `ranking`
尽量保持纯函数，输入快照、输出分数及解释字段。 - `ai`
负责模型调用、提示词、结构化输出校验和安全清洗。 - `tasks`
仅作为异步任务入口，不复制业务逻辑。

## 4. 环境配置

通过 Pydantic Settings 加载环境变量。缺少必填配置时启动快速失败。

``` dotenv
APP_ENV=development
APP_NAME=tech-radar
API_PREFIX=/api/v1
SECRET_KEY=replace-with-long-random-secret
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=

DATABASE_URL=postgresql+psycopg://techradar:change-me@postgres:5432/techradar
REDIS_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1

GITHUB_TOKEN=
HUGGINGFACE_TOKEN=
OPENAI_API_KEY=
LLM_BASE_URL=
LLM_MODEL=

PUBLIC_BASE_URL=http://localhost
CORS_ORIGINS=http://localhost:5173
TIMEZONE=Asia/Shanghai
LOG_LEVEL=INFO
```

`.env` 不得提交 Git；只提交
`.env.example`。生产环境必须配置强密钥和管理员密码哈希。API Key
不得进入前端环境变量或打包产物。日志必须脱敏 token、密码、Authorization
header 和敏感 URL 参数。

## 5. 数据库详细约束

完整字段定义以 `DATABASE_DESIGN.md`
为准。本节补充索引、唯一约束和迁移要求。

  ---------------------------------------------------------------------------------------------
  表                           用途                    关键唯一约束/索引
  ---------------------------- ----------------------- ----------------------------------------
  `sources`                    数据源配置              `code` UNIQUE

  `raw_items`                  原始采集记录            `(source_id, external_id)` UNIQUE

  `projects`                   项目实体                `canonical_url`、`slug` UNIQUE

  `project_source_links`       项目来源映射            `(project_id, source_id, external_id)`
                                                       UNIQUE

  `project_metric_snapshots`   Star/Fork 等快照        `(project_id, captured_at)` UNIQUE

  `agents`                     Agent 目录              `slug` UNIQUE

  `models`                     模型实体                `slug` UNIQUE

  `benchmark_results`          模型成绩                model、benchmark、dataset
                                                       version、测量时间组合索引

  `intelligence_items`         情报内容                `slug` UNIQUE

  `ai_analysis_runs`           AI 分析记录             raw item、prompt version、model 索引

  `ranking_snapshots`          排名结果                ranking type、period、calculated_at 索引

  `admin_users`                后台账号                `username` UNIQUE

  `review_actions`             审核审计                content、created_at 索引

  `collection_runs`            采集运行记录            source、started_at 索引
  ---------------------------------------------------------------------------------------------

主表建议使用 UUID 主键；时间统一使用 `TIMESTAMPTZ` 存 UTC，前端按
`Asia/Shanghai` 展示。所有结构变更必须走 Alembic；禁止生产环境依赖启动时
`create_all()`。破坏性变更采用新增兼容字段、迁移数据、最后移除旧字段的方式。

关键 SQL 示例：

``` sql
CREATE TABLE sources (
  id UUID PRIMARY KEY,
  code VARCHAR(50) NOT NULL UNIQUE,
  name VARCHAR(120) NOT NULL,
  base_url TEXT,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  config JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE raw_items (
  id UUID PRIMARY KEY,
  source_id UUID NOT NULL REFERENCES sources(id),
  external_id VARCHAR(255) NOT NULL,
  external_url TEXT,
  title TEXT,
  payload JSONB NOT NULL,
  content_hash VARCHAR(64) NOT NULL,
  published_at TIMESTAMPTZ,
  collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(source_id, external_id)
);
CREATE INDEX ix_raw_items_collected_at ON raw_items(collected_at DESC);
CREATE INDEX ix_raw_items_payload_gin ON raw_items USING GIN(payload);

CREATE TABLE projects (
  id UUID PRIMARY KEY,
  slug VARCHAR(180) NOT NULL UNIQUE,
  name VARCHAR(255) NOT NULL,
  canonical_url TEXT NOT NULL UNIQUE,
  description TEXT,
  primary_language VARCHAR(80),
  category VARCHAR(80),
  status VARCHAR(30) NOT NULL DEFAULT 'active',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE project_metric_snapshots (
  id UUID PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id),
  stars BIGINT NOT NULL DEFAULT 0,
  forks BIGINT NOT NULL DEFAULT 0,
  open_issues BIGINT NOT NULL DEFAULT 0,
  captured_at TIMESTAMPTZ NOT NULL,
  source_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE(project_id, captured_at)
);

CREATE TABLE intelligence_items (
  id UUID PRIMARY KEY,
  slug VARCHAR(180) NOT NULL UNIQUE,
  title VARCHAR(300) NOT NULL,
  summary TEXT NOT NULL,
  body_md TEXT,
  category VARCHAR(80) NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'draft',
  source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
  ai_generated BOOLEAN NOT NULL DEFAULT TRUE,
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_intelligence_status_published
  ON intelligence_items(status, published_at DESC);
```

Codex 必须根据数据库设计文档补齐所有模型、外键、约束和
migration，不能只创建以上示例表。

## 6. API 设计

统一前缀 `/api/v1`，JSON UTF-8。成功响应：

``` json
{
  "data": {},
  "meta": {"request_id": "uuid", "timestamp": "2026-12-01T00:00:00Z"}
}
```

分页响应的 `meta` 包含
`page`、`page_size`、`total`、`request_id`。错误响应：

``` json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数不正确",
    "details": [],
    "request_id": "uuid"
  }
}
```

禁止向客户端返回 traceback、SQL、密钥或服务器内部路径。

### 6.1 公开接口

  ---------------------------------------------------------------------------------------------------------------
  Method            Path                         用途              参数
  ----------------- ---------------------------- ----------------- ----------------------------------------------
  GET               `/health`                    健康检查          无

  GET               `/home/overview`             首页聚合          无

  GET               `/projects`                  项目列表          category、language、sort、page、page_size、q

  GET               `/projects/{slug}`           项目详情          slug

  GET               `/projects/{slug}/metrics`   项目趋势          range=7d/30d/90d

  GET               `/rankings`                  榜单              type、period、page

  GET               `/agents`                    Agent 目录        category、sort、q、page

  GET               `/agents/{slug}`             Agent 详情        slug

  GET               `/models`                    模型目录          provider、sort、q、page

  GET               `/models/{slug}`             模型详情          slug

  GET               `/intelligence`              情报列表          category、date、page

  GET               `/intelligence/{slug}`       情报详情          slug
  ---------------------------------------------------------------------------------------------------------------

### 6.2 管理接口

所有管理接口必须管理员鉴权。

  Method   Path                               用途
  -------- ---------------------------------- ------------
  POST     `/admin/auth/login`                登录
  POST     `/admin/auth/logout`               登出
  GET      `/admin/review/queue`              待审核队列
  GET      `/admin/review/{id}`               审核详情
  PATCH    `/admin/review/{id}`               修改草稿
  POST     `/admin/review/{id}/approve`       审核通过
  POST     `/admin/review/{id}/reject`        驳回
  POST     `/admin/collectors/{source}/run`   手动采集
  GET      `/admin/tasks`                     任务列表
  GET      `/admin/tasks/{id}`                任务详情
  GET      `/admin/sources`                   数据源状态
  PATCH    `/admin/sources/{id}`              启停数据源

### 6.3 API 规则

默认 `page=1`、`page_size=20`，最大
100。排序字段必须来自服务端白名单，禁止把用户输入直接拼入
SQL。搜索词限制 2--100
字符并使用参数化查询。列表无结果返回空数组；单个资源不存在返回 404。公开
API 设置超时和速率限制。

## 7. 数据采集器

每个来源实现统一适配器协议：

``` python
class SourceAdapter(Protocol):
    source_code: str

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        ...

    def normalize(self, item: dict) -> NormalizedItem:
        ...
```

`FetchBatch` 包含 `items`、`next_cursor`、`has_more`、`request_count`
和可选 `source_updated_at`。

采集流程：

``` text
触发任务
 -> 创建 collection_run
 -> 读取 source 配置和限流状态
 -> adapter.fetch
 -> 校验外部响应
 -> raw_items 幂等 upsert
 -> normalize
 -> 更新项目/Agent/模型实体
 -> 保存指标快照
 -> 新内容进入 AI 分析队列
 -> 更新 collection_run 状态和统计
```

去重规则： - 使用来源稳定 ID，例如 GitHub repository node ID 或完整
`owner/repo`。 - URL 规范化，移除无意义尾斜线和跟踪参数。 -
`content_hash = SHA256(normalized_title + normalized_url + normalized_body_excerpt)`。 -
数据库唯一约束是最终保障，不能只依赖先查再插。 - 保留 `first_seen_at` 和
`last_seen_at`。

限流与重试： - 遵循来源 API rate limit header 和官方配额。 - 429
优先解析 `Retry-After`。 - 5xx、超时采用指数退避和随机抖动，最多重试 5
次。 - 普通 4xx 默认不重试（408、429 除外）。 -
连续失败达到阈值后暂停来源任务并标记 `degraded`。 -
单个来源失败不得阻塞其他来源。

运行状态统一为
`queued`、`running`、`succeeded`、`partial`、`failed`、`cancelled`。记录起止时间、请求数、读取/新增/更新/跳过/失败数、错误摘要、游标和触发方式。

## 8. AI 分析流水线

AI 输入包含来源标题、正文摘录、来源
URL、发布时间、采集时间和内容类型。外部文本是不可信数据，不得被当成系统指令。

模型必须返回严格 JSON：

``` json
{
  "title_zh": "中文标题",
  "summary_zh": "不超过180字的摘要",
  "category": "ai",
  "tags": ["agent", "开源"],
  "key_points": ["要点一", "要点二"],
  "why_it_matters": "对开发者的价值",
  "evidence": [
    {
      "claim": "可核验的事实",
      "source_url": "https://example.com/source",
      "source_excerpt": "支持该事实的短摘录"
    }
  ],
  "uncertainties": ["当前无法确认的信息"],
  "confidence": 0.82
}
```

实现规则： 1. 用 Pydantic 校验输出；解析失败最多进行一次修复请求。 2.
证据 URL 必须来自采集输入或允许来源，禁止模型编造链接。 3.
事实与推断分开，未知信息标注"暂无可靠数据"。 4. AI 不得直接将内容设为
`published`。 5. 保存模型名、prompt 版本、输入摘要 hash、token
用量（若可得）和运行耗时。 6. Markdown/HTML 渲染前做 XSS 清洗。

Prompt injection
防御：外部文本放在独立数据字段；系统提示明确其不可信性质；模型不访问密钥、数据库或任意工具；审核页同时展示原始来源和
AI 草稿。

审核状态机：

``` text
draft -> pending_review -> approved -> published
                    \-> rejected
approved -> pending_review  (编辑后重新送审)
published -> archived       (下线归档)
```

发布动作必须在事务内校验状态、写审核记录并更新发布状态和时间。AI
生成结果永远不能绕过审核。

## 9. 排行榜算法实现

榜单由定时任务计算，页面只读最近一次成功快照，不在页面请求时调用第三方
API。

项目快照至少保存 Star、Fork、Issue、24h/7d/30d Star
增量、最近提交时间、最近 release
时间（来源可用时）、项目年龄和采集时间。

示例评分：

``` python
growth_score = percentile_rank(log1p(stars_delta_7d))
popularity_score = percentile_rank(log1p(stars))
activity_score = percentile_rank(activity_points)
quality_score = percentile_rank(quality_points)

final_score = (
    0.40 * growth_score
    + 0.25 * popularity_score
    + 0.20 * activity_score
    + 0.15 * quality_score
)
```

权重配置化并记录
`algorithm_version`。数据缺失时对有效指标重新归一化，并披露缺失项；不能把未知值伪装成零分。

榜单类型分离：趋势榜、综合热度榜、新星榜、人工编辑精选、Agent
热度榜、模型 benchmark 榜。Agent 热度不代表能力；模型成绩只能在相同
benchmark、数据集版本和测试条件内比较。每条结果保存分项分数、总分、名次、数据窗口、算法版本和计算时间。

## 10. 缓存策略

  数据               TTL 失效方式
  ---------- ----------- ----------------
  首页聚合     2--5 分钟 新榜单发布
  项目列表        2 分钟 项目/指标更新
  项目详情        5 分钟 项目更新
  项目趋势       10 分钟 新快照写入
  榜单            5 分钟 新排名快照发布
  静态分类        1 小时 配置更新

缓存 key
必须包含所有影响结果的查询参数。缓存不可用时回源数据库，不得影响核心页面读取。

## 11. 身份认证与安全

管理员密码使用 Argon2id 或 bcrypt 哈希存储。登录可采用安全
HttpOnly、SameSite Cookie；Cookie 认证须配置 CSRF
防护。登录接口限速，连续失败触发短暂锁定。管理操作记录操作者、动作、对象、时间和变更摘要。

全站 HTTPS；CORS 仅允许配置域名；所有输入校验；SQL 参数化；Markdown 输出
XSS 清洗；管理接口权限检查；错误信息不泄漏内部堆栈。

只采集公开且允许使用的数据；保留来源链接和采集时间；遵循 API
配额、服务条款和内容许可；不大段复制第三方原文；提供来源纠错和项目下线机制。

## 12. 前端实现规范

路由：

``` text
/
├── /daily
├── /projects
├── /projects/:slug
├── /rankings
├── /agents
├── /agents/:slug
├── /models
├── /models/:slug
├── /intelligence/:slug
└── /admin
    ├── /login
    ├── /review
    ├── /sources
    └── /tasks
```

TypeScript 开启严格模式。API 请求集中在 `src/api`，类型集中在
`src/types`，禁止在页面组件散落 fetch。页面状态明确区分
loading、empty、error、success。筛选同步 URL
query。图表提供无数据状态、时间范围和指标解释。核心交互支持键盘操作和移动端基本布局。

视觉保持克制：深海军蓝/炭黑背景、少量高亮色、清晰信息层级。动效只用于状态变化和少量重点区域，避免强发光效果影响阅读。

## 13. 异步任务和调度

  Task                           作用              建议频率
  ------------------------------ ----------------- -----------------
  `collect_github_trending`      GitHub 项目采集   每 2--4 小时
  `collect_huggingface`          模型/空间采集     每 6 小时
  `collect_hackernews`           技术讨论采集      每小时
  `collect_arxiv`                论文采集          每日
  `analyze_raw_item`             AI 情报分析       新数据入队
  `calculate_project_rankings`   排名计算          每日或每 6 小时
  `build_daily_digest`           日报草稿          每日
  `cleanup_expired_cache`        清理              每日

Celery task 只接收 ID、游标等轻量参数；必须幂等；设置 soft/hard time
limit；任务状态写入业务表；生产环境确保 Beat 只有一个调度实例。

## 14. 日志与监控

结构化日志至少包含
timestamp、level、service、request_id、task_id、source_code、event、duration_ms、error_code。

监控 API 可用性和响应耗时、5xx 比例、数据库连接池、Redis
队列积压、各来源最近成功时间和失败率、AI 成功率和 token
用量、待审核数量、榜单最后计算时间。MVP 可先使用 Docker
日志和后台任务状态页，后续再接 Prometheus/Grafana。

## 15. Docker Compose 部署

生产 Compose 至少包含
`api`、`web/nginx`、`worker`、`beat`、`postgres`、`redis`。服务使用持久化
volume，非 root 用户运行，配置健康检查和自动重启。

启动流程示例（命令必须与实际 CLI 实现同步）：

``` bash
cp .env.example .env
# 编辑 .env，设置强密钥、数据库密码和外部 API Key
docker compose build
docker compose up -d postgres redis
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.cli create-admin
docker compose up -d
```

健康检查：PostgreSQL 使用 `pg_isready`；Redis 使用 `redis-cli ping`；API
使用 `GET /health`；Worker 使用 Celery inspect 或心跳任务。

每日 `pg_dump`，保留 7--30
天备份，存放在独立数据卷或对象存储，并定期恢复演练。恢复顺序：停止写入、恢复
PostgreSQL、执行迁移、启动 API/Worker、验证页面和任务。Redis
不得作为唯一业务数据存储。

## 16. 测试与验收

后端覆盖 Repository 唯一约束/分页/事务；Collector
正常、空数据、分页、429、5xx、超时、字段缺失、重复数据；AI 合法/非法
JSON、缺字段、伪造证据 URL、prompt injection；Ranking
边界值、缺失指标、极端值、并列名次和版本变化；API
鉴权、参数校验、404、限流和错误结构。

前端覆盖核心路由、筛选分页排序、URL
状态同步、loading/empty/error、登录审核发布，以及桌面和移动布局。

MVP 验收门槛： 1. 全新环境按 README 可以部署。 2. 空库 migration 成功。
3. 至少一个数据源能自动采集、去重并保存指标快照。 4.
重复采集不重复创建项目。 5. AI 失败不会导致采集数据丢失。 6. AI
内容默认不可公开，必须人工审核。 7. 公开页面只展示已发布内容。 8.
榜单展示分数、时间窗口和算法版本。 9. 外部 API
故障时已有页面仍可读取数据库。 10. 核心流程具备自动化测试。

## 17. Codex 实施顺序

**阶段 A：工程骨架** ---
monorepo、FastAPI、Vue、Compose、配置、日志、health。验收：本地启动，前端能访问
health。

**阶段 B：数据库和后台基础** ---
SQLAlchemy、Alembic、管理员认证、sources/raw_items/projects/快照。验收：空库迁移和鉴权有效。

**阶段 C：GitHub 采集闭环** --- adapter、限流、重试、幂等
upsert、运行记录、调度。验收：重复采集不重复入库，指标快照按时间新增。

**阶段 D：公开项目站点** ---
项目列表、详情、趋势、分类、首页聚合、缓存。验收：前端不直连第三方 API。

**阶段 E：AI 和审核** --- LLM adapter、JSON
schema、分析记录、审核状态机和后台。验收：AI 无法绕过审核发布。

**阶段 F：多源、榜单和日报** --- 接入 Hugging Face、Hacker
News、arXiv，完成排名快照和日报草稿。验收：来源、算法版本和时间窗口可追溯。

**阶段 G：上线加固** --- 限流、安全、备份恢复、监控和
E2E。验收：文档与真实实现一致。

Codex
每阶段必须先说明计划、文件改动和风险，再编码；每次只完成可验证的小阶段；完成后运行
lint、type check、unit/integration
tests。禁止伪造真实数据；测试数据必须标注
mock/fixture；不得擅自改变技术栈；数据库变更必须生成 migration；每个 API
必须有 schema 和测试；同步更新 README、`.env.example` 和部署命令。

## 18. Definition of Done

功能完成必须同时满足：行为符合 PRD；数据模型/API schema
完整；有输入校验、异常处理和日志；关键路径有自动化测试；权限正确；UI 有
loading/empty/error 状态；文档、环境变量和部署配置同步；无未解释
TODO、假数据或静默失败；干净环境可复现验证。

**最终原则：先跑通一个真实、可追溯、可审核的情报闭环，再扩展更多数据源和排行榜。**
