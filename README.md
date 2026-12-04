<div align="center">

简体中文 · [English](#english)

<img src="docs/logo.svg" width="104" height="104" alt="TECH RADAR">

# TECH RADAR

**把全球开源项目、AI 模型与社区讨论，整理成可核验的中文技术情报**

每天自动采集 GitHub · Hugging Face · Hacker News · arXiv · SWE-bench，
每条都带来源、时间窗口与算法版本；AI 整理的内容按来源可信度自动审核后发布，编辑可随时复核与下架。

[![Live](https://img.shields.io/badge/线上-www.chidan365.cn-22d3ee?style=flat-square)](https://www.chidan365.cn/)
[![Python](https://img.shields.io/badge/Python-3.12-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Vue](https://img.shields.io/badge/Vue-3-42b883?style=flat-square&logo=vue.js&logoColor=white)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169e1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Locales](https://img.shields.io/badge/i18n-6%20languages-8b5cf6?style=flat-square)](#多语言)
[![Tests](https://img.shields.io/badge/tests-31%20passing-3fb950?style=flat-square)](#测试)
[![License](https://img.shields.io/badge/license-private-6e7681?style=flat-square)](#数据来源与合规)

[为什么做](#为什么做) · [界面](#界面) · [功能](#功能) · [多语言](#多语言) ·
[架构](#架构) · [安装](#本地启动windows-已验证) · [部署](#部署到云服务器) ·
[定时任务](#定时任务celery-beat-asia-shanghai) · [数据来源](#数据来源与合规)

</div>

---

## 为什么做

中文技术圈的信息是散的：项目在 GitHub，模型在 Hugging Face，讨论在 Hacker News，
论文在 arXiv，基准成绩在各自的主页。想判断「过去一天发生了什么」，得开五个标签页，
还得自己分辨哪些是炒作、哪些是真进展。

TECH RADAR 把这些汇到一处，并且**把可信度写进页面**：每个数字都标注来源与采集时间，
每个榜单都带算法版本与时间窗口，AI 生成的文字在通过自动审核前不会出现在公开页面。

**不做的事**：不编造数据，不做未标注来源的排名，不把 AI 的推测当成事实。

## 功能

| 模块 | 做什么 |
|---|---|
| **每日情报** | 按 `Asia/Shanghai` 自然日汇总当日采集结果，分项目、讨论、论文三栏 |
| **GitHub 项目** | 星标快照、24h/7d/30d 增长、按分类与语言筛选、项目对比 |
| **AI Agent** | 编码类 Agent 的社区关注度榜，标注「关注度不等于能力」 |
| **大模型** | Hugging Face 收录模型、下载量、许可证、SWE-bench 成绩 |
| **Token 套餐榜** | 103 个国内外订阅套餐，按月费排序，标注官方来源与核验日期 |
| **排行榜** | 六个榜单，每个都带算法版本、时间窗口与候选覆盖说明 |
| **主题榜** | 16 个主题由关键词规则归类，只做分组，不做质量排序 |
| **深度解读** | 从 README 生成项目定位、工作原理、适用场景、落地前需确认项 |
| **后台审核** | 待审核队列、数据源启停、任务记录、日报生成、访客统计 |

## 界面

| 每日情报 | 排行榜 |
|---|---|
| ![每日情报](docs/screenshots/daily-zh.png) | ![排行榜](docs/screenshots/rankings-zh.png) |

| GitHub 项目 | AI Agent |
|---|---|
| ![GitHub 项目](docs/screenshots/projects-zh.png) | ![AI Agent](docs/screenshots/agents-zh.png) |

| 大模型 | Token 套餐榜 |
|---|---|
| ![大模型](docs/screenshots/models-zh.png) | ![Token 套餐榜](docs/screenshots/plans-zh.png) |

| 主题榜 | 项目对比 |
|---|---|
| ![主题榜](docs/screenshots/topics-zh.png) | ![项目对比](docs/screenshots/compare-zh.png) |

英文界面（右上角语言切换，或页脚「语言」栏）：

![English home](docs/screenshots/home-en.png)

## 多语言

界面文案分两套字典存储（`baseMessages` + `screenMessages`），六种语言各自完整，切换后写入
`localStorage` 并立即重载当前页。

内容本身只有中文与英文两版（`description_zh` / `description_en`），接口按请求语言返回**单一语言**，
不会中英混排：

- `Accept-Language` 或 `?lang=` 决定返回哪一列，缺省为中文
- 界面切到 日本語 / Русский / Tiếng Việt 时，内容回退英文——比回退中文更可读
- 卡片摘要按语言分别生成：中文列纯中文，英文列纯英文，产品名保留原文

## 架构

```mermaid
flowchart LR
  subgraph 采集
    A1[GitHub] --> B[适配器]
    A2[Hugging Face] --> B
    A3[Hacker News] --> B
    A4[arXiv] --> B
    A5[SWE-bench] --> B
  end

  B --> C[原始数据]
  C --> D[规范化与去重]
  D --> E[(PostgreSQL)]

  E --> F[规则引擎 / LLM]
  F --> G[待审核队列]
  G -->|自动审核 · 每小时| H[已发布]
  G -.->|编辑复核 / 下架| G

  H --> I[公开 API]
  I --> J[Vue 3 前端]
  E --> K[Celery Beat 定时任务]
```

- **单体优先**：MVP 不拆微服务，采集、分析、审核、发布在同一个后端里解耦
- **故障隔离**：每个数据源独立适配器，一个源失败不阻断其他源
- **双列内容**：`description_zh` / `description_en` 各存一份，接口按请求语言返回单一语言
- **审核闸门**：`in_review` 的内容不会出现在公开 API，只有 `published` 可读。自动审核每小时运行一次，按来源可信度阈值放行；编辑可随时复核或下架

## 目录

```
apps/api/        FastAPI 服务、采集器、排名引擎、AI 流水线、Celery 任务
apps/web/        Vue 3 单页应用（首页/日报/项目/榜单/Agent/模型/后台）
deploy/          部署辅助文件
docker-compose.yml
.env.example
```

## 本地启动（Windows 已验证）

前置：Python 3.12、Node 20+、Docker（Postgres/Redis）或本机 Postgres/Redis。

```bash
# 1. 数据库与缓存（示例端口，避免与本机其它服务冲突）
docker run -d --name techradar-pg -e POSTGRES_USER=techradar -e POSTGRES_PASSWORD=<pw> \
  -e POSTGRES_DB=techradar -p 55432:5432 postgres:16-alpine
docker run -d --name techradar-redis -p 56379:6379 redis:8.2-alpine

# 2. 后端
cd apps/api
uv venv --python 3.12 .venv
uv pip install -p .venv/Scripts/python.exe -e ".[dev]"
cp ../../.env.example .env          # 填写 DATABASE_URL / ADMIN_PASSWORD / CORS_ORIGINS
.venv/Scripts/python.exe -m app.cli init-db        # 建表 + 分类 + 数据源
.venv/Scripts/python.exe -m app.cli create-admin   # 由环境变量创建管理员
.venv/Scripts/python.exe -m app.cli collect --source all
.venv/Scripts/python.exe -m app.cli rank
.venv/Scripts/python.exe -m app.cli build-report
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8100

# 3. 前端
cd apps/web
npm install
npm run dev      # http://localhost:5180 ，/api 代理到 127.0.0.1:8100
```

`python -m app.cli bootstrap` 一次完成建表、种子、全量采集、排名与日报草稿。

## 部署到云服务器

完整步骤见 **`docs/DEPLOY.md`**。服务器上速览：

```bash
sudo bash deploy/server-setup.sh          # 装 Docker + 防火墙（一次性）
cp .env.example .env && vi .env           # SECRET_KEY / 两个密码 / PUBLIC_BASE_URL
sudo bash deploy/release.sh --seed        # 构建 + 迁移 + 种子 + 采集 + 启动
```

访问 `https://<域名>/`。
只有 `web`(nginx) 对外暴露；API 仅在内网，由 nginx 反代 `/api`。

## Docker Compose（本地或手动）

```bash
cp .env.example .env   # 设置 SECRET_KEY、POSTGRES_PASSWORD、ADMIN_PASSWORD(_HASH)
docker compose build
docker compose up -d postgres redis
docker compose run --rm api python -m alembic upgrade head
docker compose run --rm api python -m app.cli init-db
docker compose run --rm api python -m app.cli create-admin
docker compose up -d            # api / worker / beat / web(nginx :80)
```

健康检查：`GET /health`、`pg_isready`、`redis-cli ping`。worker 与 beat 分离，beat 仅一个实例。
镜像自带 `alembic/`，因此迁移在容器内即可执行。

## 关键约定

- 时间：数据库存 UTC，日报窗口按 `Asia/Shanghai` 自然日；`published_at` / `collected_at` / `observed_at` 不混用。
- 发布：`in_review` 的草稿不会出现在公开 API；只有 `published` 的内容可被读取（`tests/test_api.py` 覆盖）。
- 排名：百分位 + `log1p`，缺失指标剔除后重新归一化；Agent 榜是社区关注度，不是能力榜；模型分数只在同一 benchmark 与同一 agent 配置内排序。
- 采集：每个数据源独立适配器与失败隔离，429/5xx 指数退避并尊重 `Retry-After`，同一来源对象不重复入库。
- 安全：管理员会话为 HttpOnly Cookie + CSRF Token，密码 Argon2id；公开接口限流；错误响应不泄漏堆栈。
- AI 分析：详情页的"深度解读"由 `app/services/deep_analysis.py` 从 README 生成，字段（定位、工作原理、
  典型场景、落地前确认）与短卡片分析分开存储。README 优先走 jsDelivr CDN（不消耗 GitHub 60 次/小时的
  匿名配额），取不到才回退 REST API。所有调用受 `LLM_DAILY_BUDGET_USD` 硬上限约束，超额自动退回规则引擎。
- 模型：OpenCode Go 的 `hy4-flash`（$0.07/$0.281 每百万 token，Go 月额度 $100）。OpenCode 要求每个会话在
  `x-opencode-session` 头带一个 id，缺失会被拒（MissingSessionID），`llm_headers()` 统一生成。
- 低成本时段：高峰为 UTC 01:00–04:00 与 06:00–10:00（周一至五，按 2 倍计费），其余时段含周末按标价。
  深度解读与描述翻译因此排在 UTC 17:10/19:10/21:10/23:10（北京时间 01:10/03:10/05:10/07:10，各 40 条），
  由 Celery Beat 触发；手动补跑用 `python -m app.cli deep-analysis --workers 8`。

## 定时任务（Celery Beat，Asia/Shanghai）

服务起来后自动运行，无需人工触发。全部时间按北京时间：

| 时间 | 任务 | 说明 |
|---|---|---|
| 每 30 分钟 | Hacker News | 社区讨论 |
| 每 3 小时 :15 | GitHub | 星标快照与项目同步 |
| 每 6 小时 :05 | Hugging Face | 模型与下载量 |
| 02:30 | arXiv | 论文摘要 |
| 04:45 | SWE-bench | 基准成绩 |
| 05:20 | 模型价格 | 供应商价目 |
| 05:35 | 编程套餐 | 订阅方案 |
| 05:50 | 模型简介回填 | 纯规则，不调 LLM、不联网 |
| 每 6 小时整点 | 排行榜重算 | 版本化快照 |
| 23:55 | 日报草稿 | 当日采集完成后再生成 |
| 01:10 / 03:10 / 05:10 / 07:10 | 深度分析 | 夜间低价时段，每轮上限 40 条 |
| 02:40 / 06:40 | 简介补全 | 仅缺失时调用 LLM |

数据内容为双列存储（`_zh` / `_en`），前端按当前语言请求，接口不会返回另一种语言。

## 运维

```bash
cd apps/api && .venv/Scripts/python.exe -m alembic upgrade head   # 迁移（唯一变更 schema 的方式）
cd apps/api && .venv/Scripts/python.exe -m app.cli sitemap --output ../web/public/sitemap.xml
./deploy/backup.sh                 # pg_dump + 14 天保留
./deploy/restore.sh <dump>         # 停写 → 恢复 → 迁移 → 起服务 → 健康检查
```

管理入口为 `/admin/login`（账号见 `ADMIN_USERNAME`，密码见 `ADMIN_PASSWORD`）。审核队列、数据源启停与手动采集、任务记录、日报生成/发布、
审核日志均在后台可见；所有写操作二次确认并写入 `review_actions`。

## 测试

```bash
cd apps/api && .venv/Scripts/python.exe -m pytest -q
cd apps/web && npm run typecheck && npm run build
```

## 数据来源与合规

GitHub REST API 与公开 trending 页面、Hugging Face Hub API、Hacker News Firebase API、arXiv API、
SWE-bench 官方 experiments 仓库。仅采集公开数据，不绕过登录/验证码；摘要以转述为主并链接回原文。
地球夜景影像来自 NASA Earth Observatory（公有领域，经 Wikimedia Commons 获取）。

---

<a id="english"></a>

## English

A Chinese-language intelligence site for the global developer ecosystem. It
collects public data from GitHub, Hugging Face, Hacker News, arXiv and SWE-bench,
then publishes Chinese summaries that always state their source, time window and
algorithm version. AI-drafted text stays invisible until a human approves it.

**Live: <https://www.chidan365.cn/>**

| Layer | Stack |
|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Storage | PostgreSQL 16, Redis |
| Jobs | Celery worker + beat, timezone `Asia/Shanghai` |
| Web | Vue 3, TypeScript, Vite, ECharts |
| Deploy | Docker Compose behind Nginx and Caddy |

The interface ships in six locales (简体中文, 繁體中文, English, 日本語, Русский,
Tiếng Việt). Content exists in Chinese and English only; a reader on another
locale gets the English copy rather than a mix of both.

### What it refuses to do

- No invented numbers: every figure links to the page it came from.
- No unlabelled rankings: each list names its window, version and coverage.
- No AI text without review: drafts wait for an operator before publication.
