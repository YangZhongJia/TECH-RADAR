# TECH RADAR · 测试 AI 频道（`/testing`）需求与技术实现

> 版本：v1.0  
> 日期：2026-12-08  
> 代码库：`E:\JY\工作文档\yang\tech_radar`  
> 读者：后续执行编码的 AI / 工程师  
> 文档性质：可直接拆成开发任务的 PRD + 技术设计，不是市场方案

---

## 0. 先读这三条

1. **不重写、不换域名、不新开项目。** 在现有 TECH RADAR 上增加 `/testing` 频道，复用现有采集、项目库、榜单、后台、部署。
2. **P0 只做四件事：测试 AI 入口、工具库、订阅、管理台。** 不做会员、支付、课程、社区、App、小程序。
3. **所有状态变更走 POST；所有站外链接带 UTM；所有 `/testing` 公开页可预渲染；榜单不卖排名。**

### 0.1 一句话定位

> **测试工程师的 AI 工具情报：每天 3 分钟，知道哪个值得试、哪个别碰。**

### 0.2 当前基线（已核对代码与线上站）

| 项 | 现状 |
|---|---|
| 前端 | Vue 3.5 + vue-router 4.5 + Vite 7，SPA，无 Pinia，API 客户端在 `apps/web/src/api/client.ts` |
| 后端 | FastAPI 0.115 + SQLAlchemy 2.0 + PostgreSQL 16 + Alembic + Celery/Redis |
| 公开 API | `apps/api/app/api/public.py`，统一 `Envelope`，错误用 `AppError` |
| 后台 | `apps/api/app/api/admin.py` + `apps/web/src/views/admin/*`，Cookie 会话 + CSRF |
| 部署 | Docker Compose，nginx 托管 SPA，`/api/` 反代 FastAPI，`try_files $uri $uri/ /index.html` |
| 现有内容 | 436 个已发布项目、797 个 sitemap URL、日报、榜单、对比、Agent、模型、Token 套餐 |
| 现有增长设施 | 只有站内 `page_views`、点赞、反馈、提交；**没有订阅、没有邮件、没有 UTM 归因、没有测试工具库** |
| 现有 SEO | SPA 空壳；实体页 title 仍是“项目详情 · TECH RADAR”；无 canonical、无 `og:image`、无 JSON-LD；仓库内 `sitemap.xml` 仍指向 `localhost:5180` |

### 0.3 本文档的边界

- 本文档定义 **P0（必须上线）**、P1（上线后 2–4 周）、P2（3 个月后）三档。
- P0 的代码任务默认在 7–10 个工程日内可完成；内容任务（30 个工具、3 篇实测、1 篇 launch 清单）由运营同步准备，不由编码 AI 编造。
- 所有新功能都必须能在现有 Docker Compose 单机部署上跑通；不引入 Kubernetes、消息队列之外的中间件。

---

## 1. 产品目标与非目标

### 1.1 目标

| 时间 | 目标 |
|---|---|
| 7 天 | `/testing` 上线；30 个工具、3 篇实测、1 篇 launch 清单可访问；订阅可用 |
| 30 天 | 100 个确认订阅；能看清“访问 → 提交 → 确认”的漏斗；TesterHome/知乎至少各带来一次可归因流量 |
| 60 天 | 1,000 周 UV；至少 3 个测试公众号/社区转载或引用 |
| 90 天 | 3 个赞助/内训/报告意向；不追求大规模广告收入 |

### 1.2 非目标（P0 明确不做）

- 不做新品牌、新域名、新代码库。
- 不做会员体系、支付、课程平台、社区论坛。
- 不做自动写完整篇文章的“AI 小编”；AI 只做初稿/结构化，结论必须人工确认。
- 不做多语言内容翻译；新栏目先中文，英文只做工具摘要字段，其他语言回退中文。
- 不做复杂推荐算法；首页推荐用人工 `featured_rank`。
- 不做程序化 SEO 批量生成薄内容；工具页必须有 300 字以上人工编辑内容。

---

## 2. 用户、定位与编辑方针

### 2.1 唯一主用户

**一线测试工程师（1–5 年经验），想用 AI 提效，但不敢在项目里落地。**

他们有三个典型状态：

1. 用过 ChatGPT/Claude 写用例、改脚本；
2. 被“AI 测试神器”的宣传轰炸过，但不知道哪个真能用；
3. 担心引入工具后的维护成本、数据安全、团队接受度。

内容要解决的是第三个状态：**“能不能用、坑在哪、替掉谁、适合什么团队。”**

次要用户：测试开发/自动化工程师、QA 负责人。P0 不为他们单独做内容，但工具页的“适合团队/采购注意”要能让他们看懂。

### 2.2 三条内容线

| 内容线 | 说明 | 示例 |
|---|---|---|
| AI 做测试 | 用例生成、UI/接口自动化、Mock、测试数据、缺陷分析 | “AI 生成测试用例的 5 个坑” |
| 测试 AI | LLM/Agent/RAG 的评测、红队、幻觉、回归 | “怎么给 RAG 做回归测试” |
| 测试人的 AI 工作方式 | Prompt、脚本、工具链、职业变化 | “测试工程师的 10 个常用 Prompt” |

比例建议：**80% 测试视角 + 20% 通用重要情报**。通用内容放在“全部情报”，不抢首页主位。

### 2.3 编辑方针（写进后台校验）

- 日报每天最多 5 条；每条必须有“对测试意味着什么”，不允许只放标题。
- 工具页必须有明确 `verdict`：`worth_trying` / `watch` / `avoid` / `reference`。
- 每个工具至少 3 条优点、3 条限制；不足则不能发布。
- 价格、部署方式、最近核验日期必须填写；缺失则 `status=draft`。
- 赞助内容必须显示 `sponsor_label`；赞助不得影响 `editor_score`、排序、榜单。
- 不用“最强”“第一”“碾压”等无法验证的词；不用未标注来源的对比数据。

### 2.4 页面文案基线

首页 hero（替换现有“看见技术趋势，发现下一个机会”）：

> **测试工程师的 AI 工具情报**  
> 每天 3 分钟，知道哪个值得试、哪个别碰。  
> `[看本周实测]` `[逛工具库]`

`/testing` hub hero：

> **AI 测试工具库**  
> 不转述发布会，只给能落地的结论：能不能用、坑在哪、替掉谁。

---

## 3. 信息架构与路由

### 3.1 公开路由

| 路由 | 页面 | 说明 |
|---|---|---|
| `/` | 首页 | hero 改为测试 AI；保留日报/榜单入口；新增“本周实测/工具库” |
| `/testing` | 测试 AI hub | 新频道主入口 |
| `/testing/tools` | 工具库列表 | 筛选、搜索、排序 |
| `/testing/tools/:slug` | 工具详情 | 结论、评分、优缺点、价格、替代关系、实测 |
| `/testing/reviews` | 实测列表 | 长文列表 |
| `/testing/reviews/:slug` | 实测详情 | Markdown 正文 + 工具卡 |
| `/subscribe` | 订阅落地页 | 也可用弹窗/内嵌表单，保留独立页做投放 |
| `/subscribe/confirm` | 确认订阅 | 读取 URL fragment `#token=`，按钮 POST 确认 |
| `/subscribe/confirmed` | 订阅成功 | 成功态 + 推荐阅读 |
| `/subscribe/unsubscribed` | 退订成功 | 成功态 + 重新订阅入口 |
| `/subscribe/preferences` | 订阅偏好 | 频率、兴趣 |

现有 `/daily`、`/projects`、`/rankings`、`/topics`、`/agents`、`/models`、`/compare`、`/about`、`/submit`、`/feedback` 全部保留。

### 3.2 导航调整

侧栏顺序改为：

1. 测试 AI（`/testing`）
2. 每日情报（`/daily`）
3. 工具库（`/testing/tools`）
4. 实测（`/testing/reviews`）
5. 排行榜（`/rankings`）
6. GitHub 项目（`/projects`）
7. 主题榜（`/topics`）
8. AI Agent（`/agents`）
9. 大模型（`/models`）
10. 项目对比（`/compare`）
11. 提交项目（`/submit`）

`Token 价格榜`、`开发与测试`、`产品设计` 降为二级入口，不删。

### 3.3 `/testing` hub 页面结构

按顺序：

1. **Hero**：一句话定位、`本周实测` CTA、`订阅` CTA、三个数字（已收录工具 / 已发布实测 / 最近核验）。
2. **本周值得试**：3 张工具卡，人工 `featured_rank`，每张有 verdict、一句话结论、价格/部署标签。
3. **按场景找工具**：10 个分类卡片，显示数量。
4. **最新实测**：3 篇，显示 verdict、测试日期、工具名。
5. **今日测试 AI 日报**：3–5 条，来自 `daily_reports` 中测试相关条目；每条一句“对测试意味着什么”。
6. **工具库预览**：最新/最高分 6 个，带“查看全部”。
7. **订阅块**：一句“每周一，3 个值得试的 AI 测试工具”，邮箱输入 + 同意勾选。

### 3.4 工具详情页结构

1. 面包屑：`测试 AI / 工具库 / {name}`
2. 标题区：logo、名称、vendor、分类、`verdict` 大标签、`editor_score`、`last_verified_at`
3. 结论框：一句话“值得试/再等等/别碰”，适合谁、不适合谁
4. 快速事实：价格、部署、开源/闭源、语言/平台、官网、GitHub（如有）
5. “它能替掉谁 / 它替不掉谁”
6. 功能拆解（`features`）
7. 优点 / 限制（各 3 条以上）
8. 上手成本与坑（人工写的 `description_md_zh` 的一部分）
9. 关联实测（`testing_reviews`）
10. 来源与核验：官网、文档、价格页、核验日期
11. CTA：`访问官网`（带 UTM/outbound 事件）、`订阅更新`

### 3.5 实测详情页结构

1. 标题、dek、verdict、测试日期、测试环境
2. 正文 Markdown（`body_md`）
3. 工具卡（价格、部署、评分）
4. “适合谁 / 不适合谁”
5. 订阅 CTA
6. 相关实测

正文渲染复用现有 `InlineMarkdown` 和 `IntelligenceDetailView` 的 h2/p/ul 解析方式；不为新页面引入前端 Markdown 库。

---

## 4. 内容模型与分类法

### 4.1 分类常量

新增 `apps/api/app/services/testing_taxonomy.py`：

```python
TESTING_CATEGORIES: list[tuple[str, str, str]] = [
    ("test_case_generation", "用例生成", "从需求/接口/页面生成测试用例、测试点、边界值"),
    ("ui_automation", "UI 自动化", "Playwright/Selenium/Cypress 等 UI 自动化的 AI 增强"),
    ("api_testing", "接口测试", "接口用例生成、Mock、契约测试、流量回放"),
    ("performance", "性能测试", "压测脚本生成、结果分析、容量评估"),
    ("security", "安全测试", "漏洞扫描、模糊测试、红队、依赖风险"),
    ("test_data", "测试数据", "造数、脱敏、数据合成、环境数据管理"),
    ("defect_analysis", "缺陷分析", "日志聚类、根因定位、缺陷去重、失败归因"),
    ("llm_eval", "大模型评测", "LLM/Agent/RAG 的评测、红队、幻觉与回归"),
    ("test_management", "测试管理", "用例管理、测试计划、质量度量、报告"),
    ("observability", "可观测性", "日志、指标、链路追踪在测试/排障中的 AI 用法"),
]
```

枚举：

```text
pricing_model: open_source | free | freemium | paid | enterprise | unknown
deployment:    saas | self_hosted | hybrid | unknown
verdict:       worth_trying | watch | avoid | reference
status:        draft | published | archived
```

### 4.2 工具页内容门槛

发布前必须满足：

- `summary_zh` 40–200 字；
- `description_md_zh` ≥ 300 个中文字符；
- `pros` ≥ 3 条，`cons` ≥ 3 条；
- `best_for` ≥ 1 条，`not_for` ≥ 1 条；
- `pricing_model` 不为 `unknown`，`price_note` 有具体价格或“免费/需询价”；
- `deployment` 不为 `unknown`；
- `last_verified_at` 在 90 天内；
- 有 `website_url`；如有 GitHub，填 `repo_url` 或绑定 `project_id`。

不满足的工具只能存 `draft`，前台不可见，sitemap 不收录。

### 4.3 内容配比（P0 上线前）

| 内容 | 数量 | 说明 |
|---|---:|---|
| 工具 | 30 | 覆盖 10 个分类；重点分类 3 个以上，冷门分类至少 1 个；没有已发布工具的分类暂不展示 |
| 实测 | 3 | 1 篇工具实测、1 篇方法论、1 篇对比 |
| Launch 清单 | 1 | “436 个项目里，测试工程师真正能用的 7 个” |
| 日报 | 每天 | 3–5 条测试相关，人工加一句判断 |

P0 的 seed 数据可以是占位内容，但**上线前必须替换成真实核验内容**；编码 AI 不得编造价格、评分、测试结论。

---

## 5. 数据模型

所有新表加在 `apps/api/app/db/models.py`，沿用 `TimestampMixin`、`UUID(as_uuid=True)`、`JSONB` 风格。新增 Alembic 迁移，不改现有表结构。

### 5.1 `testing_tools`

```python
class TestingTool(Base, TimestampMixin):
    __tablename__ = "testing_tools"
    __table_args__ = (
        Index("ix_testing_tools_status_category", "status", "category_key"),
        Index("ix_testing_tools_featured", "featured_rank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    vendor: Mapped[str | None] = mapped_column(String(160))
    website_url: Mapped[str] = mapped_column(Text, nullable=False)
    repo_url: Mapped[str | None] = mapped_column(Text)
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    logo_url: Mapped[str | None] = mapped_column(Text)

    category_key: Mapped[str] = mapped_column(String(60), nullable=False)
    summary_zh: Mapped[str] = mapped_column(String(300), nullable=False)
    summary_en: Mapped[str | None] = mapped_column(String(300))
    description_md_zh: Mapped[str] = mapped_column(Text, nullable=False)
    description_md_en: Mapped[str | None] = mapped_column(Text)

    pricing_model: Mapped[str] = mapped_column(String(30), nullable=False, default="unknown")
    price_note: Mapped[str | None] = mapped_column(String(200))
    deployment: Mapped[str] = mapped_column(String(30), nullable=False, default="unknown")
    features: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)  # [{title, body}]
    pros: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)       # [str]
    cons: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)       # [str]
    best_for: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)   # [str]
    not_for: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)    # [str]

    editor_score: Mapped[float | None] = mapped_column(Numeric(4, 1))
    verdict: Mapped[str] = mapped_column(String(30), nullable=False, default="watch")
    tested_at: Mapped[date | None] = mapped_column(Date)
    last_verified_at: Mapped[date | None] = mapped_column(Date)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    featured_rank: Mapped[int | None] = mapped_column(Integer)
    sponsor_label: Mapped[str | None] = mapped_column(String(60))
    seo_title: Mapped[str | None] = mapped_column(String(200))
    seo_description: Mapped[str | None] = mapped_column(String(300))
```

约束/索引建议：

- `slug` 唯一；
- `project_id` 可空，一个 project 最多绑定一个 tool（可在服务层校验，不强制 DB 唯一）；
- `editor_score` 0–100，服务层校验；
- `featured_rank` 越小越靠前，空值不参与；
- `status` 默认 `draft`。

### 5.2 `testing_reviews`

```python
class TestingReview(Base, TimestampMixin):
    __tablename__ = "testing_reviews"
    __table_args__ = (
        Index("ix_testing_reviews_status_published", "status", "published_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    tool_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("testing_tools.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    dek: Mapped[str | None] = mapped_column(String(500))
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    body_md_en: Mapped[str | None] = mapped_column(Text)
    verdict: Mapped[str] = mapped_column(String(30), nullable=False, default="reference")
    tested_at: Mapped[date | None] = mapped_column(Date)
    test_env: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    author: Mapped[str] = mapped_column(String(120), nullable=False, default="TECH RADAR")
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seo_title: Mapped[str | None] = mapped_column(String(200))
    seo_description: Mapped[str | None] = mapped_column(String(300))
```

`test_env` 形状：

```json
{"browser": "Chrome 131", "os": "macOS 15", "project": "示例 Web 项目", "dataset": "20 条需求 / 80 个接口"}
```

### 5.3 `subscribers`

```python
class Subscriber(Base, TimestampMixin):
    __tablename__ = "subscribers"
    __table_args__ = (
        UniqueConstraint("email_hash", name="uq_subscribers_email_hash"),
        Index("ix_subscribers_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    email: Mapped[str | None] = mapped_column(String(320))
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    frequency: Mapped[str] = mapped_column(String(20), nullable=False, default="weekly")
    interests: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    source: Mapped[str | None] = mapped_column(String(80))
    utm_source: Mapped[str | None] = mapped_column(String(120))
    utm_medium: Mapped[str | None] = mapped_column(String(120))
    utm_campaign: Mapped[str | None] = mapped_column(String(160))
    referrer: Mapped[str | None] = mapped_column(Text)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    confirm_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    confirm_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manage_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    manage_token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bounce_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
```

`status`：`pending` / `confirmed` / `unsubscribed` / `bounced` / `deleted`。  
`frequency`：`weekly` / `daily` / `major`。  
`interests`：`ai_testing_tools` / `ai_testing_practice` / `industry` / `jobs`（P0 只用前三个）。

### 5.4 `subscriber_events`

```python
class SubscriberEvent(Base):
    __tablename__ = "subscriber_events"
    __table_args__ = (
        Index("ix_subscriber_events_subscriber_created", "subscriber_id", "created_at"),
        Index("ix_subscriber_events_event_created", "event", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    subscriber_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscribers.id", ondelete="CASCADE"))
    event: Mapped[str] = mapped_column(String(30), nullable=False)
    source: Mapped[str | None] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

`event`：`requested` / `confirmed` / `unsubscribed` / `resubscribed` / `preferences_updated` / `email_sent` / `email_failed` / `deleted`。

### 5.5 `email_campaigns` / `email_deliveries`

```python
class EmailCampaign(Base, TimestampMixin):
    __tablename__ = "email_campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    preheader: Mapped[str | None] = mapped_column(String(300))
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    segment: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin_users.id"))
    total_recipients: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sent_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class EmailDelivery(Base):
    __tablename__ = "email_deliveries"
    __table_args__ = (
        UniqueConstraint("campaign_id", "subscriber_id", name="uq_email_delivery_campaign_subscriber"),
        Index("ix_email_deliveries_campaign_status", "campaign_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    campaign_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_campaigns.id", ondelete="CASCADE"))
    subscriber_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscribers.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

`status`：`draft` / `queued` / `sending` / `sent` / `failed`；delivery：`pending` / `sent` / `failed` / `skipped`。

### 5.6 `analytics_events`

```python
class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"
    __table_args__ = (
        Index("ix_analytics_events_name_created", "event_name", "created_at"),
        Index("ix_analytics_events_source_created", "utm_source", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_name: Mapped[str] = mapped_column(String(40), nullable=False)
    path: Mapped[str] = mapped_column(String(300), nullable=False)
    visitor_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(64))
    referrer: Mapped[str | None] = mapped_column(Text)
    utm_source: Mapped[str | None] = mapped_column(String(120))
    utm_medium: Mapped[str | None] = mapped_column(String(120))
    utm_campaign: Mapped[str | None] = mapped_column(String(160))
    utm_content: Mapped[str | None] = mapped_column(String(160))
    utm_term: Mapped[str | None] = mapped_column(String(160))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

> SQLAlchemy Declarative 已经占用了 `Base.metadata`，模型属性不能命名为 `metadata`。API JSON 中仍可叫 `metadata`，service 层写入模型时必须映射到 `payload`。

### 5.7 迁移与 seed

新增迁移（按顺序）：

1. `apps/api/alembic/versions/a1b2c3d4e5f6_add_testing_tools.py`
2. `apps/api/alembic/versions/b2c3d4e5f6a7_add_testing_reviews.py`
3. `apps/api/alembic/versions/c3d4e5f6a7b8_add_subscribers.py`
4. `apps/api/alembic/versions/d4e5f6a7b8c9_add_email_campaigns.py`
5. `apps/api/alembic/versions/e5f6a7b8c9d0_add_analytics_events.py`

新增 CLI：

```bash
python -m app.cli seed-testing --file docs/seed/testing_tools.json
# sitemap 只通过运行时 GET /sitemap.xml 输出；CLI 仅用于本地调试
```

`seed-testing` 只插入/更新 `testing_tools`、`testing_reviews` 的 `draft` 数据，不自动发布；运营在后台逐条核验后发布。
不要运行 `sitemap --output apps/web/public/sitemap.xml`；删除这个旧静态文件，避免部署后继续对外提供 localhost URL。

---

## 6. API 契约

### 6.1 通用约定

- 所有公开 API 前缀 `/api/v1`，沿用 `Envelope`：`{"data": ..., "meta": {...}}`。
- 错误沿用 `AppError`：`{"error": {"code": "...", "message": "...", "request_id": "..."}}`。
- 新增公开路由文件：
  - `app/api/testing.py`
  - `app/api/subscriptions.py`
  - `app/api/analytics.py`
  - `app/api/seo.py`（sitemap）
- 新增后台路由文件：
  - `app/api/admin_testing.py`
  - `app/api/admin_growth.py`
- 在 `app/main.py` 中 include；后台路由统一加 `Depends(require_admin)`，写操作沿用 CSRF 校验。

### 6.2 公开 API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/testing/overview` | hub 首屏数据 |
| GET | `/api/v1/testing/categories` | 分类及数量 |
| GET | `/api/v1/testing/tools` | 工具列表/筛选/搜索/排序 |
| GET | `/api/v1/testing/tools/{slug}` | 工具详情 |
| GET | `/api/v1/testing/reviews` | 实测列表 |
| GET | `/api/v1/testing/reviews/{slug}` | 实测详情 |
| POST | `/api/v1/subscriptions` | 提交订阅（双确认） |
| GET | `/api/v1/subscriptions/status` | token 查询状态（不改变状态） |
| POST | `/api/v1/subscriptions/confirm` | 确认订阅 |
| POST | `/api/v1/subscriptions/unsubscribe` | 退订 |
| POST | `/api/v1/subscriptions/resend` | 重发确认邮件 |
| GET | `/api/v1/subscriptions/preferences` | 读取偏好（token） |
| PATCH | `/api/v1/subscriptions/preferences` | 更新偏好 |
| POST | `/api/v1/events` | 前端事件（page_view / subscribe_view / outbound） |
| GET | `/sitemap.xml` | 动态 sitemap（不在 `/api/v1` 下） |
| GET | `/api/v1/feeds/weekly.xml` | 周报 RSS（P1） |
| GET | `/api/v1/badges/{slug}.svg` | 项目收录 badge（P1） |
| GET | `/api/v1/og/{type}/{slug}.png` | 动态 OG 图（P1） |

`GET /subscriptions/status` 与 `GET /subscriptions/preferences` 从请求头 `X-Subscription-Token` 读取 raw token，不把 token 放在查询串。邮件里的用户可见链接使用 fragment：`/subscribe/confirm#token=...`、`/subscribe/preferences#token=...`；前端读取后立即用 `history.replaceState` 清掉 fragment，再带请求头调用 GET。

#### `GET /api/v1/testing/overview`

响应 `data`：

```json
{
  "total_tools": 30,
  "total_reviews": 3,
  "last_verified_at": "2026-12-08",
  "featured": [/* TestingToolCard */],
  "categories": [{"key": "test_case_generation", "name": "用例生成", "count": 4}],
  "latest_reviews": [/* TestingReviewCard */],
  "daily_items": [/* IntelligenceCard，最多 5 条 */],
  "subscribe": {"weekly_issue": "2026-W50", "subscriber_count": 0}
}
```

#### `GET /api/v1/testing/tools`

Query：

| 参数 | 类型 | 说明 |
|---|---|---|
| `q` | str | ≥2 字符，搜 name/vendor/summary |
| `category` | str | `category_key` |
| `pricing` | str | 逗号分隔或多值 |
| `deployment` | str | 逗号分隔或多值 |
| `verdict` | str | 逗号分隔 |
| `sort` | str | `featured`（默认）/`score`/`updated`/`name` |
| `page` | int | 默认 1 |
| `page_size` | int | 默认 20，最大 50 |

只返回 `status=published`；`q` 用 `ilike`；`sort=score` 时空值排最后。

#### `GET /api/v1/testing/tools/{slug}`

响应 `data`：

```json
{
  "slug": "playwright-mcp",
  "name": "Playwright MCP",
  "vendor": "Microsoft",
  "category_key": "ui_automation",
  "summary_zh": "...",
  "description_md_zh": "...",
  "pricing_model": "open_source",
  "price_note": "免费 / MIT",
  "deployment": "self_hosted",
  "features": [{"title": "浏览器自动化", "body": "..."}],
  "pros": ["..."],
  "cons": ["..."],
  "best_for": ["..."],
  "not_for": ["..."],
  "editor_score": 86.0,
  "verdict": "worth_trying",
  "tested_at": "2026-12-06",
  "last_verified_at": "2026-12-08",
  "website_url": "https://...",
  "repo_url": "https://github.com/...",
  "logo_url": null,
  "sponsor_label": null,
  "project": { /* ProjectCard，可为 null */ },
  "reviews": [/* TestingReviewCard */],
  "seo": {"title": "...", "description": "..."}
}
```

#### `POST /api/v1/subscriptions`

请求：

```json
{
  "email": "reader@example.com",
  "frequency": "weekly",
  "interests": ["ai_testing_tools"],
  "source": "testing_hub",
  "utm": {"source": "testerhome", "medium": "post", "campaign": "launch_list_202612"},
  "referrer": "https://testerhome.com/topics/..."
}
```

响应：`202`，**始终**返回：

```json
{"data": {"status": "accepted"}}
```

无论邮箱已存在、已确认、已退订，都不暴露状态；已确认用户不发确认邮件，改发“你已订阅”的提醒（可选，P1）。

#### `POST /api/v1/subscriptions/confirm`

请求：`{"token": "raw-token"}`  
响应 200：`{"data": {"status": "confirmed", "frequency": "weekly"}}`  
错误：`TOKEN_INVALID` 404 / `TOKEN_EXPIRED` 410。

#### `POST /api/v1/subscriptions/resend`

请求：`{"token": "raw-token"}`（确认页从 fragment 中保留的旧/过期 token）  
响应：`202 {"data": {"status": "accepted"}}`；仅当 token hash 能查到 pending 订阅者时入队，任务会轮换 token 并重发。未知 token 返回 404；同一 token/IP 每小时最多 3 次。

#### `POST /api/v1/subscriptions/unsubscribe`

请求：`{"token": "raw-token"}`  
响应 200：`{"data": {"status": "unsubscribed"}}`；幂等。

`List-Unsubscribe` 一键请求没有 JSON body，token 在查询串；该 endpoint 必须同时接受 JSON body token 和 query token，且 `application/x-www-form-urlencoded`、空 body 都返回 200。不要把它做成只能解析 JSON 的 Pydantic body。

#### `PATCH /api/v1/subscriptions/preferences`

请求：`{"token": "raw-token", "frequency": "weekly", "interests": ["ai_testing_tools", "ai_testing_practice"]}`  
响应 200：`{"data": {"status": "ok", "frequency": "...", "interests": [...]}}`

#### `POST /api/v1/events`

请求：

```json
{
  "name": "subscribe_view",
  "path": "/testing",
  "referrer": "https://testerhome.com/...",
  "utm": {"source": "testerhome", "medium": "post", "campaign": "launch_list_202612"},
  "metadata": {"tool_slug": "playwright-mcp"}
}
```

响应 204；服务端只接受白名单事件，禁止 `/admin`、`/api` 路径；按 visitor hash + 日期去重，重复的 `page_view` 直接忽略，不另建行。

### 6.3 后台 API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/admin/testing/tools` | 工具列表（含 draft/archived） |
| POST | `/api/v1/admin/testing/tools` | 新建工具 |
| GET | `/api/v1/admin/testing/tools/{id}` | 工具详情 |
| PATCH | `/api/v1/admin/testing/tools/{id}` | 编辑 |
| POST | `/api/v1/admin/testing/tools/{id}/publish` | 发布 |
| POST | `/api/v1/admin/testing/tools/{id}/archive` | 归档 |
| POST | `/api/v1/admin/testing/tools/{id}/verify` | 更新 `last_verified_at` |
| GET | `/api/v1/admin/testing/reviews` | 实测列表 |
| POST | `/api/v1/admin/testing/reviews` | 新建实测 |
| PATCH | `/api/v1/admin/testing/reviews/{id}` | 编辑 |
| POST | `/api/v1/admin/testing/reviews/{id}/publish` | 发布 |
| GET | `/api/v1/admin/subscribers` | 订阅者列表（分页/筛选） |
| GET | `/api/v1/admin/subscribers/stats` | 订阅统计 |
| GET | `/api/v1/admin/subscribers/export.csv` | 导出 CSV |
| POST | `/api/v1/admin/subscribers/{id}/resend` | 重发确认 |
| POST | `/api/v1/admin/subscribers/{id}/unsubscribe` | 管理员退订 |
| DELETE | `/api/v1/admin/subscribers/{id}` | 删除/匿名化（PIPL） |
| GET | `/api/v1/admin/campaigns` | 邮件活动列表 |
| POST | `/api/v1/admin/campaigns` | 新建草稿 |
| PATCH | `/api/v1/admin/campaigns/{id}` | 编辑 |
| GET | `/api/v1/admin/campaigns/{id}/preview` | 预览 HTML |
| POST | `/api/v1/admin/campaigns/{id}/test` | 发测试邮件 |
| POST | `/api/v1/admin/campaigns/{id}/send` | 入队发送 |
| GET | `/api/v1/admin/campaigns/{id}` | 发送统计 |
| GET | `/api/v1/admin/analytics/funnel` | 增长漏斗 |
| GET | `/api/v1/admin/analytics/sources` | 来源/UTM 统计 |
| GET | `/api/v1/admin/seo/health` | SEO 缺项统计 |

后台错误码沿用现有 `AppError`；新增：

```text
INVALID_EMAIL            422
SUBSCRIBE_RATE_LIMITED   429
TOKEN_INVALID            404
TOKEN_EXPIRED            410
CAMPAIGN_EMPTY           422
CAMPAIGN_NOT_SENDABLE    409
EMAIL_SEND_FAILED        502
```

---

## 7. 订阅系统（P0 核心）

### 7.1 设计原则

- **双确认（double opt-in）**：提交邮箱后必须点邮件里的确认，才算订阅。
- **不暴露邮箱是否存在**：提交接口永远返回 `accepted`。
- **状态变更只用 POST**：邮件里的链接落到前端确认页，页面再 POST；避免邮件安全扫描器自动确认/退订。
- **一封邮件一个退订链接**：每封订阅后的邮件都带 `List-Unsubscribe` 和可见的“退订”链接。
- **不买名单、不导入通讯录、不群发无关内容**。

### 7.2 状态机

```text
             submit                 confirm
  (none) ─────────────► pending ─────────────► confirmed
                           │                      │
                           │ expire 7d            │ unsubscribe
                           ▼                      ▼
                    仍为 pending             unsubscribed
                                                  │
                                     explicit resubmit（重新双确认）
                                                  ▼
                                               pending

  confirmed ── 连续 3 次同步投递失败 ──► bounced
  any ── delete request ──► deleted（清空 email，保留 email_hash 用于抑制）
```

### 7.3 提交流程

1. 前端 `SubscribeForm` 收集 `email`、`frequency`、`interests`、同意勾选、来源/UTM。P0 UI 只开放 `frequency=weekly`；`daily`/`major` 先保留数据值，不展示。
2. `POST /api/v1/subscriptions`：
   - 去空格、转小写；用务实正则校验（含 `@` 和 `.`，长度 5–320），不引入 `email-validator`。
   - 计算 `email_hash = hmac_sha256(PII_HASH_SECRET, email)`；按 IP + email_hash 限流（P0 进程内 5 次/小时；P1 换 Redis）。
   - 查 `subscribers`：
      - 不存在：创建 `pending`，写 `requested` 事件，入队确认邮件。
      - `pending`：查最近一条 `requested` 事件；若 10 分钟内已发过，直接返回 accepted；否则更新偏好并再入队，token 由任务重发时轮换。
     - `confirmed`：不重发确认，返回 accepted（可选发“你已订阅”提醒，P1）。
     - `unsubscribed`：重置为 `pending`，重新双确认，写 `requested`/`resubscribed`。
     - `bounced`：允许重新确认；清除 bounce_count。
     - `deleted`：按新订阅处理，但保留 `email_hash` 防重复。
3. 请求线程只入库/更新 subscriber，然后入队 `techradar.send_confirmation_email(subscriber_id)`；**不在请求里生成 raw token**，否则 Celery 任务拿不到原文。
4. Celery 任务生成 `confirm_token = secrets.token_urlsafe(32)`，存 `confirm_token_hash=sha256(raw)`、7 天过期，提交后再发信。任务重试时轮换 token，只有最新一封邮件里的链接有效。
5. 邮件链接：`{PUBLIC_BASE_URL}/subscribe/confirm#token={raw}`；fragment 不会进入服务器或 nginx access log。
6. 前端确认页读取 fragment，清掉地址栏中的 token，再带 `X-Subscription-Token` 调 `GET /api/v1/subscriptions/status` 显示脱敏邮箱（`a***@example.com`）；用户点“确认订阅”后 `POST /confirm`，token 放 JSON body。
7. 确认成功：`status=confirmed`、`confirmed_at=now`、清空 confirm token；写 `confirmed` 事件；生成/轮换 `manage_token_hash`；入队欢迎邮件。

### 7.4 Token 规则

| Token | 用途 | 存储 | 有效期 |
|---|---|---|---|
| `confirm_token` | 确认订阅 | `confirm_token_hash` | 7 天，单次使用 |
| `manage_token` | 退订/偏好 | `manage_token_hash` + `manage_token_version` | 长期；重新订阅或撤销时 `version += 1` |

- raw token 只出现在邮件链接中，不写日志、不进 URL 参数之外的数据库。
- 查询用 hash 等值匹配；不使用可逆加密。
- 过期确认 token 返回 `TOKEN_EXPIRED`，前端显示“重新发送确认邮件”。
- 退订/偏好接口幂等：重复调用返回成功。
- `manage_token` 必须能由任务在每次发信时重新算出，不能只存一个随机 raw token 的 hash：

```python
raw = base64url(hmac_sha256(secret_key, f"manage:{subscriber.id}:{subscriber.manage_token_version}"))
subscriber.manage_token_hash = sha256(raw)
```

- 发 campaign 时按同样公式重新计算 raw；数据库只用于 hash 反查。重新订阅时 version+1 并立即清空 `manage_token_hash`，旧邮件里的退订链接随即失效；确认后再生成新 hash。删除订阅者时清空 `manage_token_hash`。
- `List-Unsubscribe` 的一键退订链接必须在 URL 里带 token，这是邮件协议限制；应用日志不得打印它，nginx 对该精确路径关闭 access log 或脱敏 `$args`。如果上游还有 Caddy 等反代，也要做同样的日志脱敏。

### 7.5 邮件发送实现

新增 `apps/api/app/services/email.py`：

```python
def send_email(
    *,
    to: str,
    subject: str,
    html: str,
    text: str,
    headers: dict[str, str] | None = None,
) -> None:
    ...
```

- `EMAIL_PROVIDER=console`：只允许 development/test；把脱敏收件人、主题、正文写入本地日志，不真发。`APP_ENV=production` 时若配置为 `console`，启动直接报错，避免把确认 token 打进生产日志。
- `EMAIL_PROVIDER=smtp`：标准库 `smtplib` + `EmailMessage`，STARTTLS，超时 15s。
- 不新增邮件 SaaS 依赖；后续要换 Resend/SES，只替换 `send_email` 实现。
- 发送放在 Celery task 中，失败重试 3 次（指数退避）；不要在请求线程里同步发信。
- 发件人：`EMAIL_FROM="TECH RADAR <news@chidan365.cn>"`；`EMAIL_REPLY_TO="hello@chidan365.cn"`。
- 必须配置 SPF、DKIM、DMARC；没有域名邮箱时，P0 可临时用 QQ 邮箱，但要在上线前换域名邮箱。

新增依赖：`jinja2==3.1.5`（邮件模板）+ `mistune==3.1.4`（Markdown 渲染）。

邮件正文只使用 `mistune.create_markdown(escape=True)` 渲染，原始 HTML 一律按文本转义，不执行后台输入的 `<script>`/`<iframe>`。

模板目录：

```text
apps/api/app/templates/email/
  base.html
  confirm.html
  confirm.txt
  welcome.html
  welcome.txt
  weekly.html
  weekly.txt
  campaign.html
  campaign.txt
```

模板变量：

```text
{{ product_name }} {{ subscriber_email_masked }} {{ confirm_url }}
{{ manage_url }} {{ unsubscribe_url }} {{ issue_date }} {{ items }}
{{ preheader }} {{ body_html }} {{ preferences_url }}
```

邮件头：

```text
List-Unsubscribe: <{unsubscribe_url}>, <mailto:unsubscribe@chidan365.cn>
List-Unsubscribe-Post: List-Unsubscribe=One-Click
Precedence: bulk
Reply-To: hello@chidan365.cn
```

上面这组头只用于 campaign/weekly 等订阅后邮件；确认邮件是事务邮件，不发送 `List-Unsubscribe`/`Precedence: bulk`，避免反向拖累送达率。欢迎邮件可保留可见退订链接。

`unsubscribe_url` 指向 `POST /api/v1/subscriptions/unsubscribe?token=...`（供 `List-Unsubscribe` 一键调用）；浏览器可见链接指向 `/subscribe/preferences#token=...`。一键退订接口必须幂等，邮件客户端重复 POST 也返回成功。

### 7.6 邮件模板文案

确认邮件：

> 主题：确认订阅｜测试雷达  
> 正文：你正在订阅 TECH RADAR 的「测试雷达」。每周一早上，3 个值得试的 AI 测试工具，附上手成本和坑。  
> `[确认订阅]`（7 天有效）  
> 如果不是你本人，忽略这封邮件即可。

欢迎邮件：

> 主题：订阅成功｜每周一，3 个值得试的 AI 测试工具  
> 正文：你已订阅。先看这 3 篇：…  
> `[管理订阅偏好]` `[退订]`

周报：

> 主题：测试雷达 #{{issue}}｜本周 3 个值得试的 AI 测试工具  
> 结构：本周实测 1 篇 + 新工具 2 个 + 1 条“可以跳过” + 1 个社区讨论

### 7.7 反滥用与合规

- 提交表单必须有未预勾选的同意框，文案：“我同意接收测试雷达邮件，可随时退订。”
- 隐私政策补：收集邮箱、来源/UTM、确认时间；用途；保留期限；删除方式。
- 不在邮件里放第三方追踪像素；P0 只统计站内点击（可选）。
- 退订后立即停止所有非事务邮件；事务邮件（确认/欢迎）只在用户主动触发时发。
- 删除请求：`DELETE /admin/subscribers/{id}` 将 `email` 置空、`status=deleted`、保留 `email_hash`；记录 `deleted` 事件。
- 数据保留：`pending` 30 天清理；`unsubscribed` 30 天后清空邮箱；`analytics_events` 180 天；`email_deliveries` 12 个月。

### 7.8 管理端邮件活动（Campaign）

P0 只做“立即发送”，不做定时：

1. 运营在 `/admin/campaigns` 新建草稿：主题、preheader、Markdown 正文、segment。
2. `POST /admin/campaigns/{id}/test` 发到管理员邮箱；主题加 `[TEST]`。
3. `GET /admin/campaigns/{id}/preview` 返回渲染后的 HTML，后台 iframe 预览。
4. `POST /admin/campaigns/{id}/send`：
   - 校验 `status in (draft, failed)`；`failed` 只允许重试未发送的 delivery，`sent` 永不重发；
   - 统计 segment 内 `confirmed` 订阅者；
   - 置 `queued`，入队 `techradar.send_campaign(campaign_id)`；
   - 任务按 100 条/批发送，写 `email_deliveries`；
   - 每封都带该订阅者的 `manage_token` 生成的退订链接；
   - 完成后 `sent`，更新 `sent_count`/`failed_count`。
5. `GET /admin/campaigns/{id}` 返回统计和最近失败记录。

发送前先为该 campaign 的每个收件人建立 `email_deliveries`（依赖唯一约束防重复）；任务只处理 `pending`/`failed`，`sent` 永不重发，每 100 条提交一次事务。

Segment 形状：

```json
{"status": ["confirmed"], "interests": ["ai_testing_tools"], "source": null}
```

P1 再加 `scheduled_at`、定时任务、打开/点击统计、provider webhook。

### 7.9 周报自动化（P1）

- Celery beat：每周一 08:00 `Asia/Shanghai`。
- 自动选取：本周 1 篇 `testing_reviews` + 2 个新/更新工具 + 1 条“可以跳过” + 1 条日报。
- 生成草稿 `EmailCampaign`，运营在后台预览后点发送；不自动群发。
- 首次发送前先发测试邮件到管理员邮箱。

### 7.10 订阅验收

- 无效邮箱 422；重复提交不暴露状态；确认 token 只能用一次；过期 token 410。
- 确认后收到欢迎邮件；退订后不再收到 campaign；重新订阅需要再次确认。
- 订阅后的邮件（欢迎/周报/campaign）头包含 `List-Unsubscribe` 和 `List-Unsubscribe-Post`；确认邮件不要求。
- 退订链接在 Gmail/QQ 邮箱中可用；不登录也能退订。
- `subscriber_events` 能串出 requested → confirmed → unsubscribed。

---

## 8. 管理平台

### 8.1 导航分组

`AdminLayout.vue` 的 `nav` 改为四组：

| 组 | 项 |
|---|---|
| 内容 | 测试工具、实测、日报、审核队列 |
| 增长 | 订阅者、邮件活动、漏斗 |
| 运营 | 数据源、任务、反馈、报告 |
| 系统 | 访问统计、SEO 健康 |

保留现有页面，新增：

```text
/admin/testing/tools
/admin/testing/reviews
/admin/subscribers
/admin/campaigns
/admin/funnel
/admin/seo
```

### 8.2 总览新增卡片

`AdminOverview` 增加：

- 总订阅者 / 已确认 / 7 天新增；
- 确认率（confirmed / (confirmed + pending)）；
- 7 天 `/testing` 访问（来自 `page_views` 或 `analytics_events`）；
- 已发布工具数 / 实测数；
- 最近一次 campaign 状态；
- 待核验工具数（`last_verified_at` 超过 90 天）。

### 8.3 测试工具管理

列表列：名称、分类、verdict、评分、价格、部署、状态、最近核验、更新时间、操作。

筛选：状态、分类、verdict、pricing、deployment、关键词。

编辑器字段（全部对应数据模型）：

- 基本信息：name、slug、vendor、website_url、repo_url、project_id、logo_url；
- 分类：category_key；
- 摘要：summary_zh、summary_en；
- 正文：description_md_zh、description_md_en（Markdown textarea，带预览）；
- 商务：pricing_model、price_note、deployment；
- 结构化：features（title/body 列表）、pros、cons、best_for、not_for（每行一条）；
- 结论：editor_score、verdict、tested_at、last_verified_at；
- 发布：status、featured_rank、sponsor_label；
- SEO：seo_title、seo_description。

校验在 `PATCH`/`publish` 时执行；不满足第 4.2 节门槛时禁止发布，并返回具体缺项。

### 8.4 实测管理

列表列：标题、关联工具、verdict、测试日期、状态、发布时间、操作。

编辑器：

- title、slug、dek、tool_id；
- body_md（Markdown，预览）；
- verdict、tested_at、test_env（JSON 键值编辑器）；
- author、cover_image_url；
- seo_title、seo_description；
- 保存草稿 / 发布。

发布时校验正文 ≥ 800 中文字符；否则只允许草稿。

### 8.5 订阅者管理

列表列：脱敏邮箱、状态、频率、来源、UTM source/campaign、创建时间、确认时间、最近发送、操作。

筛选：状态、来源、频率、日期范围、关键词（邮箱 hash 或脱敏邮箱）。

操作：

- 重发确认（仅 pending）；
- 管理员退订（二次确认）；
- 删除/匿名化（二次确认，写 `deleted` 事件）；
- 导出 CSV（当前筛选）。

CSV 列：

```text
email_masked,status,frequency,interests,source,utm_source,utm_medium,utm_campaign,created_at,confirmed_at,last_sent_at
```

CSV 防注入：单元格以 `= + - @` 开头时前置 `'`；UTF-8 BOM，便于 Excel。

### 8.6 邮件活动管理

列表列：主题、状态、segment、收件人数、成功/失败、创建人、发送时间。

编辑器：

- subject、preheader；
- body_md（Markdown，右侧预览）；
- segment：status（固定 confirmed）、interests、source；
- 保存草稿、发测试、立即发送；
- 发送前 ConfirmDialog 显示预计收件人数；
- 发送中禁用编辑；失败可重试未发送的 delivery。
- 预览 iframe 使用 `sandbox=""`，不让后台正文执行脚本。

### 8.7 增长漏斗

`GET /api/v1/admin/analytics/funnel?days=30` 返回：

```json
{
  "range_days": 30,
  "visits": 1200,
  "subscribe_views": 300,
  "submits": 80,
  "confirms": 45,
  "unsubscribes": 3,
  "rates": {"visit_to_submit": 6.67, "submit_to_confirm": 56.25, "confirm_to_unsub": 6.67},
  "sources": [
    {"source": "testerhome", "visits": 500, "submits": 30, "confirms": 18, "confirm_rate": 60.0}
  ]
}
```

口径：

- `visits`：`analytics_events` 中 `/testing%` 的 `page_view` 去重 visitor；
- `subscribe_views`：`subscribe_view` 去重 visitor；
- `submits`：`subscriber_events.requested` 去重 subscriber；
- `confirms`：`subscriber_events.confirmed` 去重 subscriber；
- `unsubscribes`：`subscriber_events.unsubscribed` 去重 subscriber；
- 来源优先 `subscriber.utm_source`，缺失用 `subscriber.source`，再缺失归 `direct`。

`visitor_hash` 沿用现有日盐，因此 30 天数字是“visitor-days”，同一人跨天会重复；P0 只用来看方向，不拿来做财务级口径。P1 再换稳定的匿名 visitor cookie。

### 8.8 SEO 健康页

`GET /api/v1/admin/seo/health` 返回：

- 已发布工具/实测缺少 `seo_title`、`seo_description`、`description_md_zh` 的数量；
- 缺少 `last_verified_at` 的工具数；
- sitemap URL 数（按类型）；
- 最近一次构建时间（P1 可存 `site_settings` 或文件）。

### 8.9 权限与审计

- P0 只有 `admin` 角色；所有后台路由 `Depends(require_admin)`。
- 写操作沿用 `X-CSRF-Token`；前端 `adminApi` 已自动带。
- 订阅者变更写 `subscriber_events`；campaign 记录 `created_by`。
- P1 增加 `editor`（只能编辑/发布内容）和 `viewer`（只读）；不要把权限塞进前端，后端必须校验。

### 8.10 交互约定

- 所有页面用 `DataState` 的 loading/error/empty 三态。
- 破坏性操作使用 `ConfirmDialog`，不用 `window.confirm`。
- 表格在 900px 以下横向滚动；编辑器单列。
- 表单错误用 `role="alert"`；保存按钮有 busy 态。
- 不在后台展示订阅者完整邮箱，CSV 也只导出脱敏邮箱；P0 不提供完整邮箱导出，避免扩大泄露面。

---

## 9. SEO、分发与分析

### 9.1 每页 Head 管理

新增 `apps/web/src/utils/seo.ts`：

```ts
export interface PageMeta {
  title: string
  description: string
  canonicalPath?: string
  image?: string
  type?: 'website' | 'article'
  robots?: string
  jsonLd?: Record<string, unknown> | Record<string, unknown>[]
}

export function usePageMeta(meta: Ref<PageMeta | null>): void
```

行为：

- 更新 `document.title`；
- 更新/创建 `meta[name=description]`；
- 更新/创建 `link[rel=canonical]`，默认 `{VITE_PUBLIC_BASE_URL}{path}`（去掉 base 末尾斜杠，避免 `//`）；
- 更新 `og:title`、`og:description`、`og:image`、`og:type`、`og:url`；
- `og:url` 必须与 absolute canonical 相同；`og:image` 若不是完整 URL 也用同一 base 补全；
- 更新 `twitter:card=summary_large_image`；
- 更新 `meta[name=robots]`；
- 替换 `<script id="page-jsonld" type="application/ld+json">`；
- 数据加载完成后设置 `document.body.dataset.prerenderReady = 'true'`；
- 组件卸载时移除 JSON-LD，避免路由间串数据。

canonical/OG URL 不能用 `window.location.origin` 兜底：预渲染时浏览器地址是 `http://web`，会生成错误绝对地址。必须使用构建期注入的 `import.meta.env.VITE_PUBLIC_BASE_URL`（由 compose build arg 把 `PUBLIC_BASE_URL` 传进去）；本地开发缺省时才回退 `window.location.origin`。JSON-LD 用 `JSON.stringify(...).replace(/</g, '\\u003c')` 写入 `textContent`。

`index.html` 默认：

```html
<title>测试雷达 · 测试工程师的 AI 工具情报 | TECH RADAR</title>
<meta name="description" content="测试工程师的 AI 工具情报：每天 3 分钟，知道哪个 AI 测试工具值得试、哪个别碰。" />
<meta property="og:image" content="https://www.chidan365.cn/og-default.png" />
```

### 9.2 Title/Description 模板

| 页面 | Title | Description |
|---|---|---|
| `/testing` | 测试雷达 · 测试工程师的 AI 工具情报 | 每周 3 个值得试的 AI 测试工具，附上手成本、坑和替代方案。 |
| `/testing/tools` | AI 测试工具库 · 30 个工具实测与对比 | 按用例生成、UI 自动化、接口测试、性能、安全等场景筛选 AI 测试工具。 |
| 工具页 | `{name} 值得用吗？AI 测试工具评测` | `{summary_zh}` + verdict |
| 实测页 | `{title} · 测试雷达实测` | `{dek}` |
| `/subscribe` | 订阅测试雷达 · 每周 3 个 AI 测试工具 | 每周一早上，3 个值得试的 AI 测试工具，附上手成本和坑。 |

### 9.3 JSON-LD

- `/testing`：`CollectionPage` + `ItemList`（featured 工具）。
- 工具页：`SoftwareApplication`（name、applicationCategory、operatingSystem、offers、aggregateRating 如有）+ `BreadcrumbList`。
- 实测页：`Article`（headline、datePublished、author、publisher）。
- 不伪造评分；没有 `editor_score` 就不输出 `aggregateRating`。

### 9.4 预渲染（P0）

目标：让百度/Google 和社交抓取器看到真实标题、正文、canonical、OG，而不是 1.6KB 空壳。

选定方案：**Playwright 构建后预渲染 + nginx 静态文件优先**，不引入 Nuxt/SSR。

新增：

```text
apps/web/scripts/prerender.mjs
apps/web/prerender.Dockerfile
```

`prerender.mjs`：

1. `PRERENDER_BASE_URL` 默认 `http://web`；
2. 从 `${base}/sitemap.xml` 读取 URL（启动时重试 5 次，最多等 30 秒）；解析 `<loc>` 后只取 path，统一拼成 `${base}${path}`，**绝对不能直接访问 sitemap 里的生产域名**；
3. P0 只保留以下 path 白名单：`/`、`/testing`、`/testing/tools`、`/testing/tools/*`、`/testing/reviews`、`/testing/reviews/*`、`/subscribe*`；sitemap 里其余 700+ 个旧页面 P0 不送进预渲染。再按 `PRERENDER_LIMIT=100` 截断；
4. 每个 path `page.goto(new URL(path, base), {waitUntil: 'networkidle'})`；
5. 等待 `body[data-prerender-ready="true"]`，超时 15s；白名单里的每个路由都必须在数据完成后调用 `usePageMeta` 设置这个标记，否则该页按失败跳过；
6. `page.content()` 写入 `dist/<path>/index.html`（`/` 写 `dist/index.html`）；
7. 失败重试 2 次，记录 URL 和错误；不要因为单页失败中断整个构建；
8. `page.emulateMedia({ reducedMotion: 'reduce' })`，避免截图/抓取时动画未完成。

Docker：

```dockerfile
# apps/web/prerender.Dockerfile
FROM node:22-bookworm-slim AS build
WORKDIR /web
ARG VITE_PUBLIC_BASE_URL
ENV VITE_PUBLIC_BASE_URL=$VITE_PUBLIC_BASE_URL
COPY package.json package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM mcr.microsoft.com/playwright:v1.49.1-jammy
WORKDIR /app
COPY --from=build /web/dist ./dist
COPY --from=build /web/node_modules/playwright-core ./node_modules/playwright-core
COPY scripts/prerender.mjs ./prerender.mjs
ENV PRERENDER_BASE_URL=http://web
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
# 先把新静态资源挂到 nginx，再渲染；渲染结果仍写 /app/dist，最后再覆盖一次 /html。
CMD ["sh", "-c", "cp -a /app/dist/. /html/ && node /app/prerender.mjs && cp -a /app/dist/. /html/"]
```

`apps/web/Dockerfile` 的 build 阶段也要加同样两行，否则 web 镜像里的 canonical 仍可能是 `http://web`：

```dockerfile
ARG VITE_PUBLIC_BASE_URL
ENV VITE_PUBLIC_BASE_URL=$VITE_PUBLIC_BASE_URL
```

Compose：

```yaml
web:
  build:
    context: ./apps/web
    args:
      VITE_PUBLIC_BASE_URL: ${PUBLIC_BASE_URL:?set PUBLIC_BASE_URL in .env}
  volumes:
    - webdist:/usr/share/nginx/html

prerender:
  build:
    context: ./apps/web
    dockerfile: prerender.Dockerfile
    args:
      VITE_PUBLIC_BASE_URL: ${PUBLIC_BASE_URL:?set PUBLIC_BASE_URL in .env}
  environment:
    PRERENDER_BASE_URL: http://web
    PRERENDER_LIMIT: 100
  volumes:
    - webdist:/html
  depends_on:
    api:
      condition: service_healthy
    web:
      condition: service_started
  profiles: ["prerender"]

volumes:
  webdist:
```

部署步骤追加：

```bash
docker compose up -d web
docker compose --profile prerender run --rm prerender
```

nginx 已支持 `try_files $uri $uri/ /index.html`；预渲染文件写入 `webdist` 后直接生效。首次挂载时 Docker 会把 web 镜像里的 `dist` 复制进 `webdist`；之后 web 镜像更新不会自动刷新已有 named volume，所以每次发布都必须执行 prerender，由它先 `cp -a /app/dist/. /html/` 刷新静态资源、渲染、再覆盖一次。

如果设置了 `TRUSTED_HOSTS`，必须把内部 host 加进去，例如 `www.chidan365.cn,chidan365.cn,web,api,localhost,127.0.0.1`；否则 prerender 访问 `http://web` 时 API/sitemap 会被 Host 校验拦截。

验收：`curl -s https://www.chidan365.cn/testing/tools/playwright-mcp | grep -E '<title>|canonical|og:title|application/ld\\+json'` 能命中真实内容。

### 9.5 Sitemap 与 robots

现有 `write_sitemap` 已能按实体生成，但仓库里的 `apps/web/public/sitemap.xml` 是 `localhost:5180` 的旧文件。P0 改为**运行时 sitemap**：

- 新增 `app/services/sitemap.py`：`build_sitemap(db, base_url) -> str`，复用现有 `write_sitemap` 的实体查询，加入 `/testing`、工具、实测、`/subscribe`。
- 新增 `GET /sitemap.xml`（`app/api/seo.py`），`Content-Type: application/xml; charset=utf-8`，`Cache-Control: public, max-age=600`。
- nginx 增加：

```nginx
location = /sitemap.xml {
    set $api_sitemap http://api:8000;
    proxy_pass $api_sitemap/sitemap.xml;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

- 用变量 `proxy_pass` 复用现有 `resolver`，否则 api 容器重建后 sitemap 会 502。exact location 必须放在 `location /` 之前。
- 删除 `apps/web/public/sitemap.xml`，不要只靠 location 覆盖。
- `robots.txt` 的 `Sitemap` 改为绝对地址：`Sitemap: https://www.chidan365.cn/sitemap.xml`。
- sitemap 只含 canonical 的 `published` 页面；`lastmod` 用 `updated_at`/`published_at`/`last_verified_at`；不包含 `draft`、`search`、带筛选参数的 URL。
- `location /` 加 `expires -1;`，避免预渲染 HTML 被浏览器/反代长期缓存；带 hash 的静态资源继续使用 7 天缓存。

### 9.6 OG / RSS / Badge

- P0：`apps/web/public/og-default.png`（1200×630，深色背景 + TECH RADAR + 测试雷达标语），所有页面共用；每页独立 `og:title`/`og:description`。
- P1：`GET /api/v1/og/{type}/{slug}.png` 动态生成；需要中文字体文件与 Pillow，或 Playwright HTML 截图；先不做。
- P1：`GET /api/v1/feeds/weekly.xml`，输出最近 20 篇实测/日报的 RSS 2.0。
- P1：`GET /api/v1/badges/{slug}.svg`，返回“Featured on TECH RADAR · 测试雷达”badge；工具页给作者提供 embed code，链接带 `utm_source=badge&utm_medium=referral`。

### 9.7 Noindex 规则

以下页面加 `<meta name="robots" content="noindex,follow">`：

- `/search`
- `/compare` 带 `repos` 参数
- `/testing/tools` 带筛选参数（`category` 以外）
- `/subscribe/confirm`、`/subscribe/confirmed`、`/subscribe/preferences`、`/subscribe/unsubscribed`
- `/admin/*`（nginx 已 disallow，仍加）
- 任何 `status != published` 的详情页（前端不应能访问）

### 9.8 UTM 与归因

命名约定：

```text
utm_source   testerhome | zhihu | wechat | jike | v2ex | x | newsletter | badge
utm_medium   post | answer | submission | dm | bio | email | referral
utm_campaign launch_list_202612 | weekly_2026w50 | playwright_mcp_202612
utm_content  card_01 | text_link | bio_link
```

所有站外链接必须带 UTM。示例：

```text
https://www.chidan365.cn/testing?utm_source=testerhome&utm_medium=post&utm_campaign=launch_list_202612
```

前端 `apps/web/src/utils/attribution.ts`：

- 首次进入时读取 `utm_*` 和 `document.referrer`；
- 存 `sessionStorage` + `localStorage`（30 天）；
- 订阅 POST、事件 POST 都带上；
- 不覆盖首次归因（first-touch），另存 `last_touch` 供 P1 使用。

### 9.9 事件与漏斗

前端 `track(name, metadata)`：

```ts
track('subscribe_view', { location: 'testing_hub' })
track('tool_outbound_click', { tool_slug: 'playwright-mcp' })
```

白名单：

```text
page_view
subscribe_view
subscribe_submit
subscribe_confirm
unsubscribe
tool_outbound_click
review_view
```

服务端：

- `POST /api/v1/events` 只接受白名单；
- 派生 `visitor_hash`（IP + UA + 日盐）与 `session_id`（`tr_sid` cookie，30 分钟）；
- 机器人按现有 `visitors.classify` 标记，不写入 `visits` 统计；
- 订阅转化以 `subscriber_events` 为准，前端事件只做辅助。

### 9.10 分发打法（一份内容，四个入口）

P0 不做全平台日更。第一篇 launch 清单：

1. 站内 `/testing` 专题页（可收藏、可订阅）；
2. TesterHome 全文帖（文末放 UTM 链接，不裸链）；
3. 2 个测试类公众号投稿/转载（标题更口语，文末作者介绍 + 站点）；
4. 知乎回答“有哪些好用的 AI 测试工具？”（全文 + 链接）。

第二篇实测：

- 站内 + 公众号 + 即刻 + V2EX「分享创造」；
- 同一篇内容拆成 3 张竖版卡片，供朋友圈/社群转发。

渠道优先级：

| 优先级 | 渠道 | 原因 |
|---|---|---|
| P0 | TesterHome | 测试人群最集中，信任度高 |
| P0 | 测试类公众号投稿 | 借现成读者，不用从 0 养号 |
| P0 | 知乎 | 长尾搜索 + 高意图 |
| P1 | 即刻 | AI/独立开发者，适合日卡 |
| P1 | V2EX | 程序员，launch 有效但非测试专属 |
| P2 | 小红书/B 站 | 需要视觉/视频产能，先不做 |

### 9.11 指标

只看四个：

- 确认订阅数（主指标）；
- 7 日回访率（`page_views` 的 visitor 重合，P1 精确化）；
- 每个渠道的 confirm 数（UTM 归因）；
- 工具页 outbound click 率（访问 → 点官网）。

PV、点赞、Stars 都是虚荣指标，不作为决策依据。

---

## 10. 非功能需求

### 10.1 性能

- `/api/v1/testing/overview` p95 < 300ms（本地/单机，数据量 30–200 工具）。
- 工具列表 p95 < 250ms；详情 p95 < 300ms。
- `/testing` 首屏 LCP < 2.5s（4G，移动端），CLS < 0.1。
- 预渲染 100 页 < 10 分钟；单页超时 15s 跳过。
- 邮件 campaign 1000 人 < 10 分钟；按 100 条/批，避免 SMTP 限流。

### 10.2 安全

- 后台写操作必须 CSRF；公开订阅/事件接口不需要 CSRF，但必须限流。
- 订阅接口按 IP + email_hash 限流；P0 进程内，P1 Redis。
- 邮件 token 只存 hash；生产日志不打印 raw token/完整邮箱；nginx 对 `List-Unsubscribe` 一键退订路径关闭 access log 或脱敏 query。
- CSV 导出防公式注入；`Content-Disposition: attachment`。
- 不允许开放重定向：确认/退订后的跳转只允许固定前端路径。
- 邮件 HTML 变量用 Jinja2 autoescape；Markdown 用 `mistune(escape=True)`，禁止 raw HTML。
- 不引入第三方追踪脚本；P0 不接 Google Analytics/百度统计，避免额外合规与性能负担。

### 10.3 隐私与合规

- 订阅同意文案、隐私政策、退订、删除四项必须齐全。
- 不购买/租借邮箱名单；不导入站外通讯录。
- 邮件里标明发件主体和联系方式。
- 删除请求 30 天内处理；保留 `email_hash` 仅用于抑制重复订阅。
- 分析事件不存 raw IP（沿用现有 `visitor_hash`）；`page_views` 已有 IP 字段，P1 评估是否脱敏。

### 10.4 可访问性

- 订阅表单：`label` 绑定、`aria-describedby` 错误、`aria-live="polite"` 成功/失败。
- 确认/退订按钮可用键盘操作；焦点可见。
- 颜色对比度不低于 4.5:1；verdict 不能只靠颜色区分，必须有文字。
- 移动端 390px 无横向滚动。

### 10.5 国际化

- P0 新文案只加 `zh-CN` 和 `en`；`zh-TW`/`ja`/`ru`/`vi` 回退 `zh-CN`（`t()` 已支持）。
- 内容字段：`summary_zh`/`description_md_zh` 必填，英文可选；英文缺失时前台回退中文。
- 不在 P0 做语言 URL/hreflang；canonical 统一中文页。

### 10.6 部署与环境变量

新增 `.env`：

```text
# 订阅/邮件
EMAIL_PROVIDER=console            # console | smtp
EMAIL_FROM=TECH RADAR <news@chidan365.cn>
EMAIL_REPLY_TO=hello@chidan365.cn
PII_HASH_SECRET=                   # 32+ chars, stable; used for subscribers.email_hash
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_STARTTLS=true
SUBSCRIPTION_CONFIRM_TTL_HOURS=168
RATE_LIMIT_SUBSCRIBE_PER_HOUR=5

# 预渲染
PRERENDER_BASE_URL=http://web
PRERENDER_LIMIT=100
```

后台 `Settings` 加同名字段；`email_provider` 默认 `console`，生产必须显式设 `smtp`，否则启动失败。`PII_HASH_SECRET` 生产必须独立于 `SECRET_KEY` 且稳定，否则换密钥会导致同一邮箱产生不同 hash。`deploy/release.sh` 在 `APP_ENV=production` 时校验这两项，以及 `PUBLIC_BASE_URL` 必须是 `https://`。

部署顺序：

1. `alembic upgrade head`；
2. `docker compose up -d api worker beat web`；
3. `docker compose --profile prerender run --rm prerender`；
4. 检查 `/sitemap.xml`、`/testing`、订阅确认邮件。

### 10.7 可观测性

- 邮件任务日志：campaign_id、subscriber_id（不打印邮箱）、成功/失败数。
- `subscriber_events` 与 `email_deliveries` 是运营排查的事实表。
- 失败率 >5% 时后台总览显示红色提示；P1 加邮件告警。
- `/health` 保持现状；新增 `/health/email`（P1）检查 SMTP 配置存在，不做真实发信。

---

## 11. 实施计划（按文件拆）

### 11.1 P0 总顺序

不要按“页面 → 接口 → 数据”倒着做。按下面顺序，保证每天都有可运行的增量：

1. **数据层**：模型 + 迁移 + 分类常量 + seed CLI。
2. **公开读接口**：overview / tools / reviews + schemas。
3. **前端 `/testing`**：hub、列表、详情、实测。
4. **订阅**：模型已在第 1 步；补 service、邮件模板、endpoints、前端表单/确认页。
5. **后台**：工具/实测 CRUD、订阅者、campaign、漏斗。
6. **SEO/分析**：head、sitemap、prerender、events、UTM。
7. **测试与部署**：pytest、typecheck、build、prerender、smoke。

### 11.2 后端文件

| 文件 | 动作 |
|---|---|
| `apps/api/app/db/models.py` | 加 `TestingTool`、`TestingReview`、`Subscriber`、`SubscriberEvent`、`EmailCampaign`、`EmailDelivery`、`AnalyticsEvent` |
| `apps/api/app/services/testing_taxonomy.py` | 新建分类/枚举/校验常量 |
| `apps/api/app/services/testing.py` | 查询、序列化、发布校验、seed |
| `apps/api/app/services/subscriptions.py` | 订阅状态机、token、限流、事件 |
| `apps/api/app/services/email.py` | `send_email`、Jinja2 渲染、headers |
| `apps/api/app/services/campaigns.py` | segment 查询、delivery 创建、发送任务 |
| `apps/api/app/services/analytics.py` | 事件写入、visitor hash、漏斗 SQL |
| `apps/api/app/services/sitemap.py` | 统一 sitemap 生成（复用 CLI 查询） |
| `apps/api/app/schemas/testing.py` | 工具/实测/overview schemas |
| `apps/api/app/schemas/subscriptions.py` | 订阅请求/响应 |
| `apps/api/app/schemas/growth.py` | 后台订阅者/campaign/漏斗 schemas |
| `apps/api/app/api/testing.py` | 公开 testing 路由 |
| `apps/api/app/api/subscriptions.py` | 公开订阅路由 |
| `apps/api/app/api/analytics.py` | `POST /events` |
| `apps/api/app/api/seo.py` | `GET /sitemap.xml` |
| `apps/api/app/api/admin_testing.py` | 后台工具/实测 CRUD |
| `apps/api/app/api/admin_growth.py` | 后台订阅者/campaign/漏斗/SEO 健康 |
| `apps/api/app/main.py` | include 新路由；保留现有顺序；CORS 加 `DELETE` 和 `X-Subscription-Token` |
| `apps/api/app/core/config.py` | 新增 email/prerender/PII hash 配置；生产拒绝 `EMAIL_PROVIDER=console` |
| `apps/api/app/tasks.py` | 新增 `send_confirmation_email`、`send_welcome_email`、`send_campaign`、`purge_pending_subscribers` |
| `apps/api/app/cli.py` | 新增 `seed-testing`；`sitemap` 加 testing 实体 |
| `apps/api/pyproject.toml` | 加 `jinja2==3.1.5`、`mistune==3.1.4` |
| `apps/api/app/templates/email/*` | 确认、欢迎、周报、campaign 的 HTML/纯文本模板 |
| `apps/api/tests/test_testing_api.py` | 公开读接口/发布校验 |
| `apps/api/tests/test_subscriptions.py` | 订阅状态机/token/限流 |
| `apps/api/tests/test_admin_growth.py` | 后台 CRUD/campaign/funnel/CSV |

### 11.3 前端文件

| 文件 | 动作 |
|---|---|
| `apps/web/src/views/testing/TestingHubView.vue` | 新 hub |
| `apps/web/src/views/testing/TestingToolsView.vue` | 工具列表 |
| `apps/web/src/views/testing/TestingToolDetailView.vue` | 工具详情 |
| `apps/web/src/views/testing/TestingReviewsView.vue` | 实测列表 |
| `apps/web/src/views/testing/TestingReviewDetailView.vue` | 实测详情 |
| `apps/web/src/views/testing/SubscribeView.vue` | 订阅落地页 |
| `apps/web/src/views/testing/SubscribeConfirmView.vue` | 确认页（按钮 POST） |
| `apps/web/src/views/testing/SubscribeStatusView.vue` | 成功/退订状态 |
| `apps/web/src/views/testing/SubscribePreferencesView.vue` | 偏好 |
| `apps/web/src/components/testing/ToolCard.vue` | 工具卡 |
| `apps/web/src/components/testing/VerdictBadge.vue` | verdict 标签 |
| `apps/web/src/components/testing/ScoreMeter.vue` | 评分 |
| `apps/web/src/components/testing/ToolFilters.vue` | 分类/价格/部署筛选 |
| `apps/web/src/components/testing/SubscribeForm.vue` | 邮箱 + 同意 + 状态 |
| `apps/web/src/components/testing/ReviewCard.vue` | 实测卡 |
| `apps/web/src/views/admin/AdminTestingTools.vue` | 工具管理 |
| `apps/web/src/views/admin/AdminTestingReviews.vue` | 实测管理 |
| `apps/web/src/views/admin/AdminSubscribers.vue` | 订阅者 |
| `apps/web/src/views/admin/AdminCampaigns.vue` | 邮件活动 |
| `apps/web/src/views/admin/AdminFunnel.vue` | 漏斗 |
| `apps/web/src/views/admin/AdminSeo.vue` | SEO 健康 |
| `apps/web/src/views/HomeView.vue` | hero/CTA/模块改版；调用 `usePageMeta` 并设置 prerender ready |
| `apps/web/src/layouts/AppShell.vue` | 导航顺序/入口 |
| `apps/web/src/views/admin/AdminLayout.vue` | 后台导航分组 |
| `apps/web/src/router/index.ts` | 新路由/title keys |
| `apps/web/src/api/client.ts` | 新 API 方法 |
| `apps/web/src/types/api.ts` | 新类型 |
| `apps/web/src/utils/seo.ts` | `usePageMeta` |
| `apps/web/src/utils/attribution.ts` | UTM/首触归因 |
| `apps/web/src/utils/i18n.ts` | `zh-CN`/`en` 新 key；其他语言回退 |
| `apps/web/scripts/prerender.mjs` | 预渲染 |
| `apps/web/Dockerfile` | build 阶段注入 `VITE_PUBLIC_BASE_URL` |
| `apps/web/prerender.Dockerfile` | Playwright 预渲染镜像 |
| `apps/web/nginx.conf` | sitemap 反代、HTML 缓存头 |
| `apps/web/public/og-default.png` | 默认 OG 图 |
| `docker-compose.yml` | `webdist` volume + `prerender` profile |
| `deploy/release.sh` | 部署后跑 prerender、生成/检查 sitemap |

### 11.4 逐日计划（建议）

| 天 | 任务 | 可验收结果 |
|---|---|---|
| D1 | 模型 + 迁移 + taxonomy + seed CLI；先塞 10 个工具 | `alembic upgrade head` 成功；`seed-testing` 可重复执行 |
| D2 | testing 公开读 API + schemas + 测试 | `/api/v1/testing/overview`、`/tools`、`/tools/{slug}` 返回真实数据 |
| D3 | 前端 hub/列表/详情；首页 hero/导航 | `/testing` 可浏览、可筛选；移动端不溢出 |
| D4 | 实测 API/页面；seed 3 篇草稿 | `/testing/reviews` 可访问；发布校验生效 |
| D5 | 订阅 service + 邮件模板 + endpoints + 前端表单/确认页 | 开发环境 `EMAIL_PROVIDER=console` 能走通完整双确认 |
| D6 | 后台工具/实测 CRUD；订阅者列表/CSV | 后台可发布工具、看订阅者、导出 |
| D7 | campaign + 漏斗 + 总览卡片 + SEO 健康 | 能发测试邮件、看漏斗、看缺项 |
| D8 | head/sitemap/prerender/events/UTM | `curl` 能看到真实 title/canonical/OG；sitemap 含 `/testing` |
| D9 | 替换 30 个真实工具 + 3 篇实测；回归测试 | P0 验收清单通过 |
| D10 | 部署 + smoke + 监控 | 线上可订阅、可退订、可预渲染 |

如果只有 7 天：砍掉 D7 的漏斗可视化和 D8 的动态 OG；保留订阅、工具库、sitemap、基础 head。

### 11.5 P1（上线后 2–4 周）

- 周报自动生成草稿（不自动群发）；
- 动态 OG 图；
- RSS；
- 项目作者 badge + embed code；
- 作者/厂商 outreach 列表（轻量 CRM：联系人、状态、最近联系、是否转发）；
- CSV 导入工具；
- 定时 campaign；
- 邮件打开/点击（provider webhook 或自建 redirect）；
- 7 日回访率精确化；
- `editor`/`viewer` 角色。
- 给 `/daily`、`/projects/:slug` 等旧页面补 `usePageMeta`，再逐批加入预渲染白名单。

### 11.6 P2（3 个月后）

- 付费选型报告（先预售）；
- 企业情报订阅；
- 内训/咨询产品页；
- 赞助位/媒体资料包；
- 会员社群/课程（只有 1,000+ 铁粉后再做）。

### 11.7 Definition of Done（P0）

- [ ] 5 个迁移可正向执行；`alembic downgrade` 至少不破坏现有表。
- [ ] `pytest` 全绿；新增测试覆盖订阅状态机、发布校验、campaign 幂等、CSV 注入。
- [ ] `npm run typecheck` 与 `npm run build` 通过。
- [ ] `/testing`、工具详情、实测详情在 390px/768px/1280px 可用。
- [ ] 订阅：提交 → 确认邮件 → 确认页 → 欢迎邮件 → 退订，全链路真机验证。
- [ ] 后台：工具发布/下架、实测发布、订阅者导出、campaign 测试发送/正式发送。
- [ ] `curl` 预渲染页能命中 title/description/canonical/OG/JSON-LD。
- [ ] `/sitemap.xml` 使用 `PUBLIC_BASE_URL`，包含 `/testing`/工具/实测，不含 draft。
- [ ] 预渲染页 canonical/og:url 是 `https://www.chidan365.cn/...`，绝不是 `http://web/...`。
- [ ] 现有 `/`、`/daily`、`/projects`、`/rankings`、`/admin` 无回归。

---

## 12. 测试与验收

### 12.1 后端 pytest

新增 `apps/api/tests/test_testing_api.py`：

```text
test_testing_overview_returns_only_published
test_testing_tools_filters_by_category_and_pricing
test_testing_tool_detail_404_for_draft
test_publish_tool_requires_minimum_content
test_publish_tool_rejects_unknown_verdict
test_review_publish_requires_body
test_sitemap_includes_testing_and_excludes_drafts
```

新增 `apps/api/tests/test_subscriptions.py`：

```text
test_subscribe_invalid_email_422
test_subscribe_is_idempotent_and_does_not_enumerate
test_confirm_token_works_once
test_confirm_expired_token_410
test_confirmation_task_generates_token_after_commit
test_one_click_unsubscribe_without_json_returns_200
test_unsubscribe_is_idempotent
test_preferences_update
test_resend_rate_limited
test_manage_token_is_stable_and_revocable
test_deleted_subscriber_cannot_be_emailed
```

新增 `apps/api/tests/test_admin_growth.py`：

```text
test_admin_requires_session_and_csrf
test_create_and_publish_tool
test_archive_tool_hides_from_public
test_subscriber_csv_escapes_formula
test_campaign_send_only_confirmed
test_campaign_delivery_is_idempotent
test_funnel_counts_match_events
test_seo_health_counts_missing_fields
```

测试数据：

- 每个测试用独立 email_hash，避免污染；
- campaign 测试用 `EMAIL_PROVIDER=console`（test 环境），断言日志/`email_deliveries`，不真发；
- 订阅 token 测试直接调用 service 生成 token，避免依赖真实邮件。

### 12.2 前端手工验收

- `/testing`：首屏有 hero、featured、分类、最新实测、订阅块。
- 工具列表：分类筛选、价格筛选、排序、分页、空态。
- 工具详情：verdict/score/pros/cons/价格/核验日期/关联实测/官网 CTA。
- 订阅表单：无效邮箱提示、成功提示“去邮箱确认”、重复提交不报错。
- 确认页：显示脱敏邮箱；按钮 loading；成功后跳 confirmed；过期显示重发。
- 退订页：一键退订；显示已退订；可重新订阅。
- 移动端 390px：无横向滚动；按钮可点；表格可横向滚动。
- 键盘：Tab 顺序合理；确认/退订可回车触发；错误 `role=alert`。

### 12.3 邮件真机验收

1. `EMAIL_PROVIDER=smtp` 配好域名邮箱；
2. 用 Gmail、QQ 邮箱、Outlook 各测一次；
3. 检查：SPF/DKIM/DMARC 通过；不进垃圾箱；`List-Unsubscribe` 存在；
4. 点击确认 → 确认页 → 收到欢迎邮件；
5. 点退订 → 状态变 unsubscribed → 再发 campaign 不再收到；
6. 重新订阅 → 需要再次确认；
7. 邮件在手机端不溢出，纯文本版本可读。

### 12.4 SEO 验收

```bash
curl -s https://www.chidan365.cn/testing | grep -E '<title>|name="description"|rel="canonical"|og:title|og:image'
curl -s https://www.chidan365.cn/testing/tools/playwright-mcp | grep -E '<title>|application/ld\\+json|canonical'
curl -s https://www.chidan365.cn/sitemap.xml | grep -c '/testing/'
```

- 每页 title 不重复；description 不空；canonical 指向自身；
- 工具页 JSON-LD 是 `SoftwareApplication`；实测页是 `Article`；
- `/search`、`/compare?repos=...` 有 noindex；
- sitemap 不含 `draft`、不含 `localhost`。

### 12.5 性能验收

- `/testing` Lighthouse（mobile）Performance ≥ 80，SEO ≥ 90，Accessibility ≥ 90；
- API p95 用 `hey`/`wrk` 粗测，< 300ms；
- 预渲染 100 页日志显示成功数 ≥ 95，失败 URL 可重试；
- 邮件 campaign 1,000 人无 SMTP 断连；失败重试后可补发。

### 12.6 回滚

- 迁移全部是 additive；回滚镜像不需要 drop 表。
- 出问题先 `docker compose stop worker` 停掉邮件任务，再回滚 web/api 镜像；不要在生产把 provider 切到 console。
- 预渲染失败不影响 SPA fallback；nginx 继续返回 `index.html`。
- 订阅数据保留在 DB，不随镜像回滚丢失。

---

## 13. 风险与决策记录

### 13.1 关键决策

| 决策 | 选择 | 理由 |
|---|---|---|
| 是否重写 | 不重写，加 `/testing` | 现有采集/项目库/后台是资产；瓶颈是定位和分发，不是代码 |
| 是否新表 | 新建 `testing_tools`，可选绑定 `projects` | 商业 SaaS 没有 GitHub stars，不能硬塞进 `projects`；绑定后可复用 OSS 数据 |
| 是否复用 `IntelligenceItem` | 不复用为工具主表 | 情报是流式内容，缺价格/部署/评分；混用会污染日报 |
| 是否 SSR | 不引入 Nuxt；Playwright 预渲染 | 改动小，保留 Vue SPA；足够解决抓取/分享 |
| 邮件方案 | 标准库 SMTP + Celery + Jinja2 | 不引入 SaaS；可替换；P0 成本最低 |
| 订阅确认 | 双确认 + POST 状态变更 | 合规、避免扫描器误确认、保护送达率 |
| 榜单 | 不卖排名 | 信任是唯一资产；赞助只标 `sponsor_label` |
| 多语言 | 新栏目先中文，英文可选 | 测试人群主要中文；翻译会拖慢上线 |

### 13.2 主要风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 工具页薄内容 | SEO 不收录/降权 | 300 字门槛、3 pros/3 cons、人工核验；不批量生成 |
| 邮件进垃圾箱 | 订阅白做 | 域名邮箱、SPF/DKIM/DMARC、双确认、低频、先小批量 warm-up |
| 合规 | 退订/删除投诉 | 同意框、隐私政策、一键退订、保留期限、删除接口 |
| 赞助影响信任 | 读者流失 | 赞助标识、排名不卖、编辑独立 |
| 窄赛道天花板 | 收入有限 | 走 B2B 选型/内训/报告，不靠广告；5k–20k 精准订阅足够 |
| 范围膨胀 | 延期 | P0 清单锁定；会员/支付/课程全部 P2 |
| 预渲染陈旧 | SEO 看到旧内容 | 部署后跑 prerender；HTML `no-cache`；sitemap lastmod |
| 订阅者数据泄露 | 合规事故 | 后台脱敏、CSV 二次确认、最小权限、审计 |

### 13.3 商业化路线（不在 P0 代码里）

1. 6 个月后：赞助/内容合作（工具厂商、云测试平台、培训机构）。
2. 6–12 个月：企业内训/咨询（AI 测试落地工作坊）。
3. 12 个月：付费选型报告/企业情报订阅。
4. 12–24 个月：季度闭门会/年度报告。

P0 只把“订阅者 + 工具库 + 实测”这三块资产做扎实；没有这三块，赞助和报告都卖不出去。

---

## 14. 附录

### 14.1 订阅 API 示例

```bash
# 提交订阅
curl -X POST https://www.chidan365.cn/api/v1/subscriptions \
  -H 'Content-Type: application/json' \
  -d '{
    "email": "reader@example.com",
    "frequency": "weekly",
    "interests": ["ai_testing_tools"],
    "source": "testing_hub",
    "utm": {"source": "testerhome", "medium": "post", "campaign": "launch_list_202612"}
  }'

# 查询 token 状态（不改变状态；token 只放请求头）
curl https://www.chidan365.cn/api/v1/subscriptions/status \
  -H 'X-Subscription-Token: RAW_TOKEN'

# 确认
curl -X POST https://www.chidan365.cn/api/v1/subscriptions/confirm \
  -H 'Content-Type: application/json' \
  -d '{"token": "RAW_TOKEN"}'

# 退订
curl -X POST https://www.chidan365.cn/api/v1/subscriptions/unsubscribe \
  -H 'Content-Type: application/json' \
  -d '{"token": "RAW_TOKEN"}'

# 偏好
curl -X PATCH https://www.chidan365.cn/api/v1/subscriptions/preferences \
  -H 'Content-Type: application/json' \
  -d '{"token": "RAW_TOKEN", "frequency": "weekly", "interests": ["ai_testing_tools"]}'
```

### 14.2 Campaign API 示例

```bash
# 新建草稿
curl -X POST https://www.chidan365.cn/api/v1/admin/campaigns \
  -H 'Content-Type: application/json' \
  -H 'X-CSRF-Token: ...' \
  -b 'tr_session=...' \
  -d '{
    "subject": "测试雷达 #01｜本周 3 个值得试的 AI 测试工具",
    "preheader": "Playwright MCP 实测、2 个新工具、1 个可以跳过",
    "body_md": "## 本周实测\n...",
    "segment": {"status": ["confirmed"], "interests": ["ai_testing_tools"]}
  }'

# 发测试
curl -X POST https://www.chidan365.cn/api/v1/admin/campaigns/{id}/test \
  -H 'Content-Type: application/json' \
  -H 'X-CSRF-Token: ...' \
  -b 'tr_session=...' \
  -d '{"email": "admin@example.com"}'

# 正式发送
curl -X POST https://www.chidan365.cn/api/v1/admin/campaigns/{id}/send \
  -H 'X-CSRF-Token: ...' \
  -b 'tr_session=...'
```

### 14.3 30 个种子工具（P0 内容清单）

编码 AI 只负责把这些写成 `draft`，运营核验后再发布。分类可以调整，但不要编造价格和结论。

| # | 工具 | 分类 | 类型 |
|---:|---|---|---|
| 1 | Playwright MCP | ui_automation | 开源 |
| 2 | Chrome DevTools MCP | ui_automation | 开源 |
| 3 | Midscene.js | ui_automation | 开源 |
| 4 | Stagehand | ui_automation | 开源 |
| 5 | Browser Use | ui_automation | 开源 |
| 6 | Shortest | test_case_generation | 开源 |
| 7 | TestRigor | test_case_generation | 商业 |
| 8 | Momentic | ui_automation | 商业 |
| 9 | Checksum | test_case_generation | 商业 |
| 10 | QA Wolf | ui_automation | 商业 |
| 11 | Autify | ui_automation | 商业 |
| 12 | Applitools | ui_automation | 商业 |
| 13 | Testim | ui_automation | 商业 |
| 14 | mabl | ui_automation | 商业 |
| 15 | Katalon | test_management | 商业 |
| 16 | Functionize | test_case_generation | 商业 |
| 17 | Postman AI | api_testing | 商业/免费 |
| 18 | Apifox AI | api_testing | 商业/免费 |
| 19 | Bruno | api_testing | 开源 |
| 20 | Keploy | api_testing | 开源 |
| 21 | Schemathesis | api_testing | 开源 |
| 22 | k6 | performance | 开源 |
| 23 | Grafana k6 | performance | 商业/开源 |
| 24 | Apache JMeter | performance | 开源 |
| 25 | Locust | performance | 开源 |
| 26 | OWASP ZAP | security | 开源 |
| 27 | Semgrep | security | 开源/商业 |
| 28 | Promptfoo | llm_eval | 开源 |
| 29 | DeepEval | llm_eval | 开源 |
| 30 | Ragas | llm_eval | 开源 |

补充候选（P1）：LangSmith、Langfuse、Arize Phoenix、Braintrust、Garak、PyRIT、Inspect AI、Qase、TestRail、Testmo、Testcontainers、WireMock、Mockoon、Faker、Tonic、Sentry。

### 14.4 UTM 命名表

| 渠道 | `utm_source` | `utm_medium` | 示例 campaign |
|---|---|---|---|
| TesterHome | `testerhome` | `post` | `launch_list_202612` |
| 知乎 | `zhihu` | `answer` | `playwright_mcp_202612` |
| 公众号 | `wechat` | `submission` | `weekly_2026w50` |
| 即刻 | `jike` | `post` | `daily_card_202612` |
| V2EX | `v2ex` | `post` | `launch_list_202612` |
| X | `x` | `post` | `playwright_mcp_202612` |
| 邮件 | `newsletter` | `email` | `weekly_2026w50` |
| Badge | `badge` | `referral` | `tool_playwright_mcp` |

### 14.5 后台表单字段清单

**工具**：name、slug、vendor、website_url、repo_url、project_id、logo_url、category_key、summary_zh、summary_en、description_md_zh、description_md_en、pricing_model、price_note、deployment、features、pros、cons、best_for、not_for、editor_score、verdict、tested_at、last_verified_at、status、featured_rank、sponsor_label、seo_title、seo_description。

**实测**：title、slug、dek、tool_id、body_md、body_md_en、verdict、tested_at、test_env、author、cover_image_url、status、seo_title、seo_description。

**Campaign**：subject、preheader、body_md、segment（status/interests/source）、test email、send。

### 14.6 给编码 AI 的执行说明

把下面这段和本文档一起交给编码 AI：

```text
你正在修改 E:\JY\工作文档\yang\tech_radar。
请先完整阅读 docs/TESTING_AI_CHANNEL_PRD.md，再开始编码。
只实现 P0，不实现 P1/P2；不要重写现有站，不要改现有路由/表名，不要删除现有功能。
按文档第 11 节的顺序实现：模型/迁移 → 公开 API → 前端 /testing → 订阅 → 后台 → SEO/预渲染 → 测试。
所有新表用 SQLAlchemy 2.0 Mapped/mapped_column，迁移放 alembic/versions。
所有后台写接口必须 require_admin + CSRF；公开订阅接口必须限流、双确认、POST 改状态。
所有页面必须复用现有 DataState、ConfirmDialog、CSS 变量，不引入 UI 库。
所有新文案先加 zh-CN 和 en；其他语言回退 zh-CN。
邮件用标准库 smtplib + Jinja2；EMAIL_PROVIDER=console 时只打日志。
邮件 Markdown 用 mistune(escape=True)，禁止 raw HTML；console 仅限开发/测试，生产拒绝。
预渲染用 Playwright，不引入 Nuxt/SSR。
不要自动 git commit。
完成后运行：pytest、npm run typecheck、npm run build；报告改了哪些文件、测试结果、未完成项。
```

### 14.7 运营上线前检查

- [ ] 30 个工具的真实价格/部署/核验日期已填；
- [ ] 3 篇实测有真实测试环境，不是 AI 编的结论；
- [ ] launch 清单里的 7 个工具都实际用过；
- [ ] 隐私政策补了订阅条款；
- [ ] 域名邮箱/SPF/DKIM/DMARC 配好；
- [ ] `APP_ENV=production`、`EMAIL_PROVIDER=smtp`、`PII_HASH_SECRET` 32+ 字符、`PUBLIC_BASE_URL=https://...`；
- [ ] `unsubscribe@chidan365.cn` 邮箱别名真实可收信；
- [ ] TesterHome/知乎/公众号的 UTM 链接生成好；
- [ ] 第一封测试邮件在 Gmail/QQ/Outlook 都正常；
- [ ] 预渲染后的页面在百度/Google 抓取工具里能看到正文；
- [ ] 后台只给自己开账号，密码用密码管理器；
- [ ] 备份 `pgdata` 后再上线。

---

## 15. 附：最小验收路径（照着点一遍）

1. 打开 `/testing`，看到 hero、3 个本周推荐、10 个分类、3 篇实测、订阅框。
2. 点“用例生成”，列表只剩该分类；点一个工具，看到 verdict、评分、优缺点、价格、核验日期。
3. 点“访问官网”，新窗口打开，后台漏斗记一次 outbound（P1 可视化，P0 至少落库）。
4. 输入邮箱订阅，收到确认邮件；点确认链接，页面显示脱敏邮箱；点“确认订阅”，收到欢迎邮件。
5. 点邮件底部“退订”，状态变 unsubscribed；后台订阅者列表能看到状态变化。
6. 后台新建一个工具草稿，缺 pros/cons 时不能发布；补齐后发布，前台/sitemap 出现。
7. 后台新建 campaign，发测试邮件；确认后正式发送给 confirmed 订阅者；unsubscribed 不收。
8. `curl /testing` 能看到真实 title/description/canonical/OG；`curl /sitemap.xml` 有 `/testing` 且没有 draft。
9. 手机 390px 打开 `/testing`，不横向滚动；订阅表单可操作。
10. 现有 `/daily`、`/projects`、`/rankings`、`/admin` 正常。

---

**文档结束。**
