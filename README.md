# TECH RADAR

全球技术生态中文情报站。采集 GitHub、Hugging Face、Hacker News、arXiv、SWE-bench 的公开数据，
以中文整理成带来源、时间窗口与算法版本的情报；AI/规则生成的草稿必须经人工审核后才公开。

- 后端：Python 3.12 + FastAPI + SQLAlchemy 2 + PostgreSQL 16 + Redis + Celery
- 前端：Vue 3 + TypeScript + Vite + ECharts（自建设计系统，无 UI 框架依赖）
- 布局：顶部横向导航（窄屏折叠为下拉面板）；深色 / 白天主题可切换并本地记忆
- 图标：项目与模型使用来源自身的头像（GitHub `owner.png`、Hugging Face 组织 avatar），缺失时回退首字母
- 部署：Docker Compose + Nginx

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

访问 `http://<服务器IP>/`，后台 `http://<服务器IP>/admin/login`。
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

## 运维

```bash
cd apps/api && .venv/Scripts/python.exe -m alembic upgrade head   # 迁移（唯一变更 schema 的方式）
cd apps/api && .venv/Scripts/python.exe -m app.cli sitemap --output ../web/public/sitemap.xml
./deploy/backup.sh                 # pg_dump + 14 天保留
./deploy/restore.sh <dump>         # 停写 → 恢复 → 迁移 → 起服务 → 健康检查
```

后台入口 `/admin/login`（账号见 `ADMIN_USERNAME`）。审核队列、数据源启停与手动采集、任务记录、日报生成/发布、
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
