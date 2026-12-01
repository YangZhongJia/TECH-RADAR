# TECH RADAR --- Codex 开发实施计划

## 1. 开发策略

采用模块化单体，按垂直切片交付。每个阶段都要求代码可运行、有测试、有迁移、有文档。不要让
Codex 一次性生成整个项目。

## 2. 建议仓库结构

``` text
tech-radar/
  backend/
  frontend/
  infra/
    docker/
    nginx/
  docs/
    PRD.md
    SYSTEM_ARCHITECTURE.md
    DATABASE_DESIGN.md
    DATA_SOURCES.md
    RANKING_ALGORITHM.md
    AI_PIPELINE.md
    UI_DESIGN.md
    DEVELOPMENT_PLAN.md
  .env.example
  docker-compose.yml
  README.md
```

## 3. 阶段任务

### Phase 0：工程初始化

交付： - monorepo 目录 - FastAPI 健康检查 - Vue/Vite 项目 - Docker
Compose（Postgres、Redis、API、worker、beat、web） - `.env.example` -
README 启动步骤 - CI 基础检查（lint、typecheck、tests）

验收： - `docker compose up --build` 可启动基础服务。 - `/health`
返回健康状态。 - 前端能访问后端健康接口。 - 密钥不写入仓库。

### Phase 1：数据库与后台鉴权

交付： - SQLAlchemy 模型 - Alembic 初始迁移 - 管理员登录 - 角色校验 -
审核日志模型 - 测试 fixtures

验收： - 空数据库可迁移。 - 未登录用户无法访问 admin API。 -
密码使用成熟哈希算法存储，不保存明文。

### Phase 2：GitHub 采集闭环

交付： - GitHub Adapter - 搜索主题配置 - 仓库 upsert - 原始数据保存 -
指标快照 - 限流与重试 - 采集任务后台状态

验收： - 同一仓库重复采集不产生重复记录。 - 快照能保留历史。 - 模拟
429/500 时按策略重试。 - 无 token 或配额不足时给出可读错误。

### Phase 3：公开项目浏览

交付： - 首页基础布局 - 项目列表、搜索、筛选、分页 - 项目详情 - Star
趋势图 - GitHub 日榜/周榜 - 来源和更新时间展示

验收： - 所有列表只返回允许公开的内容。 - 无快照时不显示虚构曲线。 - URL
筛选可分享。 - 移动端布局可用。

### Phase 4：多源采集

依次接入： - Hugging Face - Hacker News - arXiv

每个源独立 Adapter、测试、任务、健康状态。一个源失败不得让其他源停止。

验收： - 每个源可独立启停。 - 原始数据可追溯。 - 去重和增量游标有效。 -
API 配额/请求频率受控。

### Phase 5：AI 分析与审核发布

交付： - Provider 抽象 - 结构化输出 schema -
分类、摘要、证据、推荐标签 - 内容哈希缓存 - 待审核列表 -
编辑、通过、驳回、撤回 - 发布后公开展示

验收： - 模型返回无效 JSON 时不发布。 - AI
输出所有关键声明有证据或标注未知。 - 未审核内容无法被公开 API 读取。 -
AI 供应商不可用时采集仍可运行。

### Phase 6：日报与榜单

交付： - 北京时间日报生成 - 日报历史页 - GitHub 新星榜 - Agent
目录/关注榜 - 模型评测来源聚合 - 算法说明页 - 历史榜单快照

验收： - 日报时间窗口正确。 - 榜单显示统计窗口和算法版本。 - Agent
社区热度榜不冒充能力榜。 - 模型来源分数不跨基准混合。

### Phase 7：生产加固

交付： - Nginx、HTTPS 部署说明 - 备份和恢复脚本 - 日志轮转 -
任务失败告警 - API 速率限制 - SEO、sitemap、robots - Playwright
核心流程测试 - 管理员操作审计

验收： - 全新服务器按文档可部署。 - 备份可恢复到测试环境。 -
核心页面和审核流程 E2E 通过。 - 生产配置没有开发默认密码和调试模式。

## 4. Codex 工作规则

每次任务： 1. 先阅读本目录相关文档。 2.
先检查现有代码和测试，不覆盖已有实现。 3. 先列出实施计划和涉及文件。 4.
小步提交，每个垂直切片可运行。 5. 添加或更新测试。 6.
执行格式化、lint、类型检查和测试。 7. 更新 README/API 文档。 8.
汇报完成项、未完成项、风险和运行命令。

禁止： - 未经确认大规模重写架构。 - 把真实 API 密钥写入代码。 - 用 mock
数据冒充生产数据。 - 把失败测试标成通过。 - 自动发布未经审核内容。 -
使用未经核实的第三方数据源。 - 为了"看起来完整"伪造榜单和图表。

## 5. 第一条 Codex 总控提示词

``` text
你正在开发 TECH RADAR，一个全球技术生态中文情报网站。
请先完整阅读 docs/PRD.md、docs/SYSTEM_ARCHITECTURE.md、
docs/DATABASE_DESIGN.md、docs/DATA_SOURCES.md、
docs/RANKING_ALGORITHM.md、docs/AI_PIPELINE.md、
docs/UI_DESIGN.md 和 docs/DEVELOPMENT_PLAN.md。

当前只执行 Phase 0：工程初始化。
不要提前实现后续阶段，不要生成虚构业务数据。
先检查仓库现状并提出实施计划，然后完成：
1. monorepo 目录；
2. Vue 3 + TypeScript + Vite 前端；
3. FastAPI 后端和 /health；
4. PostgreSQL、Redis、API、Celery worker、Celery beat 的 Docker Compose；
5. .env.example；
6. README 本地启动文档；
7. 基础 lint、typecheck、测试配置。

要求所有服务有健康检查，配置使用环境变量，密钥不得提交。
完成后运行可执行的检查和测试，报告真实结果、未完成项和启动命令。
```

## 6. 发布前检查清单

-   [ ] 所有生产数据有来源。
-   [ ] 日报时间按 Asia/Shanghai。
-   [ ] 榜单算法版本化。
-   [ ] AI 内容经过人工审核。
-   [ ] 后台鉴权有效。
-   [ ] 外部链接安全校验。
-   [ ] API 限流与任务重试有效。
-   [ ] 数据库备份可恢复。
-   [ ] 移动端可读。
-   [ ] 无虚构统计数据。
-   [ ] 隐私政策、版权/来源说明、纠错渠道已准备。
