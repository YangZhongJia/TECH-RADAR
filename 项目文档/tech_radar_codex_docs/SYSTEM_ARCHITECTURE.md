# TECH RADAR --- 系统架构设计

## 1. 架构原则

-   模块化单体优先，不在 MVP 拆微服务。
-   采集、分析、审核、发布解耦。
-   外部数据源使用 Adapter 适配器模式。
-   所有耗时任务异步执行。
-   原始数据、规范化实体、分析结果、发布内容分层保存。
-   数据源故障隔离；一个源失败不阻断其他源。
-   数据库保存 UTC 时间；日报按 Asia/Shanghai 计算。

## 2. 技术栈

  层          技术                         说明
  ----------- ---------------------------- -----------------------------------
  Web         Vue 3 + TypeScript + Vite    SPA/SSR 可后续评估，MVP 使用 Vite
  UI          Tailwind CSS                 深色科技情报站
  图表        Apache ECharts               趋势图和排行榜
  API         Python 3.12 + FastAPI        REST API
  ORM         SQLAlchemy 2 + Alembic       数据访问与迁移
  数据库      PostgreSQL 16+               主数据与历史快照
  队列/缓存   Redis                        Celery broker、缓存
  调度        Celery Beat                  周期任务
  Worker      Celery                       采集、分析、生成日报
  部署        Docker Compose + Nginx       MVP 部署
  测试        Pytest、Vitest、Playwright   后端、前端、端到端

版本应在初始化时锁定并写入
lockfile；不要使用未验证的"latest"作为生产依赖。

## 3. 逻辑架构

``` mermaid
flowchart TD
  A[External Sources] --> B[Source Adapters]
  B --> C[Raw Ingestion Store]
  C --> D[Normalize and Deduplicate]
  D --> E[Domain Entities]
  E --> F[Metrics Snapshots]
  E --> G[AI Enrichment]
  F --> H[Ranking Engine]
  G --> I[Editorial Drafts]
  H --> I
  I --> J[Admin Review]
  J --> K[Published Content]
  K --> L[FastAPI Public API]
  L --> M[Vue Web]
  N[Celery Beat] --> O[Celery Workers]
  O --> B
  O --> G
  O --> H
```

## 4. 后端模块边界

建议目录：

``` text
backend/
  app/
    main.py
    core/                 # config, security, logging, rate limits
    api/
      public/             # public read-only endpoints
      admin/              # authenticated editorial endpoints
    models/                # SQLAlchemy models
    schemas/               # Pydantic schemas
    repositories/          # persistence queries
    services/
      ingestion/
        base.py
        github.py
        huggingface.py
        hackernews.py
        arxiv.py
      normalization/
      deduplication/
      classification/
      ai/
      ranking/
      reports/
      publishing/
    tasks/
      celery_app.py
      schedules.py
      ingestion_tasks.py
      analysis_tasks.py
      report_tasks.py
    migrations/
    tests/
```

前端：

``` text
frontend/
  src/
    app/
    components/
    layouts/
    pages/
    router/
    stores/
    services/api/
    types/
    styles/
```

## 5. 数据流

1.  Scheduler 创建数据源采集任务。
2.  Adapter 拉取有限窗口内的数据，遵守 API 配额。
3.  原始响应保存到 `raw_items`，保留
    source、external_id、payload、fetched_at。
4.  Normalizer 转成统一 schema。
5.  Deduplicator 根据 source + external_id、规范化 URL、仓库全名去重。
6.  Upsert 项目/模型/文章等领域实体。
7.  指标采集器保存带时间戳的快照。
8.  AI 只分析有证据的字段，输出结构化 JSON。
9.  排名引擎使用可复现的真实指标计算。
10. 报告生成器创建草稿。
11. 管理员审核并发布。
12. 公开 API 只读取已发布内容。

## 6. 任务调度建议

-   GitHub 增量采集：每 2--4 小时；受配额约束时自动降频。
-   Hugging Face：每 6 小时。
-   Hacker News：每 30--60 分钟抓取公开 API。
-   arXiv：每日 1--2 次，关注指定分类。
-   项目指标快照：每日一次；热门项目可每 6 小时。
-   AI 分析：仅新内容或关键字段变化时触发。
-   日报生成：北京时间 06:30 左右。
-   审核提醒：日报草稿完成后。
-   不把任务调度时间视为来源事件时间。

## 7. API 设计约定

-   前缀：`/api/v1`
-   JSON；时间使用 ISO 8601 UTC。
-   分页：`limit` + `cursor` 或 `page` + `page_size`，全站统一。
-   筛选参数白名单化。
-   错误结构统一：`code`、`message`、`request_id`。
-   公开接口只读；后台写接口需要管理员角色和 CSRF/安全策略。
-   对外部数据返回 `source_url`、`source_name`、`observed_at`。

## 8. 可靠性与安全

-   所有 HTTP 请求设置 connect/read timeout。
-   429、5xx 使用指数退避和随机抖动；尊重 `Retry-After`。
-   不重试永久 4xx（除明确可恢复情况）。
-   每个 source 独立熔断/暂停。
-   Celery 任务幂等；使用唯一任务键避免重复发布。
-   密钥通过环境变量/Secret 管理，不进入 Git。
-   管理员启用强密码，生产建议增加 TOTP。
-   对 README、网页正文和模型输出均视为不可信输入，防止 prompt
    injection。
-   禁止采集器执行仓库中的脚本或安装未知依赖。
-   备份 PostgreSQL，并定期测试恢复。

## 9. MVP 部署拓扑

一台 Linux VPS 可运行： - Nginx - frontend 静态文件 - FastAPI - Celery
worker - Celery beat - PostgreSQL - Redis

MVP
可用同一台主机，但数据库应持久化卷并配置异地备份。后续按负载将数据库和
worker 拆分。
