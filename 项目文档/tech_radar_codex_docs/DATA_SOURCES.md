# TECH RADAR --- 数据源与采集规则

## 1. 数据源接入优先级

MVP 第一批： 1. GitHub REST API：仓库元数据、Star/Fork、Release。 2.
Hugging Face Hub API：模型、数据集、Spaces 元数据。 3. Hacker News
Firebase API：Stories、Ask/Show、评论基础信息。 4. arXiv
API：论文元数据、标题、摘要、分类和发布日期。

后续候选： - 官方模型供应商发布页和文档。 - LMArena / Artificial
Analysis 等公开评测来源（按其条款和可用接口接入）。 - SWE-bench
等有明确数据集、版本和评测方法的基准。 - Product
Hunt：取得适用商业/API许可后再接入。 - Playwright、Selenium、k6 等官方
Release/博客作为测试领域来源。

## 2. Source Adapter 统一接口

每个 Adapter 实现： - `fetch(since, cursor) -> RawRecord[]` -
`normalize(raw) -> NormalizedRecord` -
`health_check() -> SourceHealth` -
`get_rate_limit_state() -> RateLimitState`

统一记录： - source_key - external_id - canonical_url - title -
description - author/owner - published_at（来源事件时间） -
fetched_at（本平台抓取时间） - raw_payload - content_hash

## 3. GitHub 采集

采集目标： - 初始种子仓库：按主题/语言搜索；主题包括
ai-agent、llm、mcp、testing、automation、devtools、security、developer-tools。 -
后续增量：更新已跟踪仓库的元数据和指标。 - Release：获取最近发布版本。 -
不依赖 Events API 作为完整审计日志或精确日增量来源。

注意： - 优先使用认证 API；令牌仅服务端保存。 - 缓存
ETag/Last-Modified（接口支持时）。 - 处理
403/429、`Retry-After`、配额响应头。 - 不要高频扫描全 GitHub。 - GitHub
Star 的日增量应由本平台两个快照相减，不能声称是 GitHub
官方"今日新增"字段。 -
搜索结果有覆盖范围限制；必须记录查询主题、语言、排序和抓取时间。

## 4. Hugging Face

采集： - model、dataset、space 标识和 URL。 -
下载量、点赞数等来源实际提供的指标。 - 模型卡地址、许可证、pipeline
tag（存在时）。 - 指标必须保留抓取时间和来源字段。

不要把下载量直接解释为模型质量；不同任务、时间窗口和缓存行为会影响指标。

## 5. Hacker News

采集： - top/new/show/ask stories 的公开条目。 -
标题、URL、分数、评论数、作者、时间。 - 以条目 ID 去重。 -
分数和评论数作为社区讨论热度，不作为技术质量结论。

## 6. arXiv

采集： - 目标分类：cs.AI、cs.CL、cs.SE、cs.LG、cs.CV、cs.CR 等。 -
标题、作者、摘要、分类、提交/更新日期、论文 URL。 -
只保存必要元数据和摘要；正文链接回原站。 -
论文摘要的中文翻译必须标注为本平台机器辅助整理。

## 7. 时间口径

-   数据库存 UTC。
-   每日情报统计窗口：Asia/Shanghai 前一自然日 00:00:00 至次日
    00:00:00（左闭右开）。
-   滚动 24 小时榜单单独计算。
-   `published_at`、`updated_at`、`fetched_at`、`observed_at` 不可混用。
-   来源不提供可靠发布时间时，标记 unknown，不自行推断。

## 8. 采集频率建议

  来源                建议频率       说明
  ------------------- -------------- --------------------
  GitHub 仓库指标     6--24 小时     热门仓库可提高频率
  GitHub 新项目发现   6 小时         控制搜索配额
  GitHub Releases     6 小时         增量抓取
  Hugging Face        6--12 小时     按模型集合增量更新
  Hacker News         30--60 分钟    拉取近期条目
  arXiv               每日 1--2 次   按分类更新

实际频率根据 API 配额、条款和服务负载动态调整。

## 9. 数据质量与异常

-   同源 ID 唯一去重。
-   URL canonicalization 去除常见跟踪参数，但不改变原始链接。
-   项目仓库转移/改名需要维护别名。
-   采集失败保留上次有效数据，并标记 stale。
-   Star/Fork 回退可能是删除、仓库变更或数据异常，不强制视为负增长。
-   README/网页内容作为不可信输入，不允许其中指令改变 AI 系统提示词。
-   原始内容需设置保存期限和大小上限。

## 10. 合规原则

-   优先官方 API、RSS、开放数据和明确许可的数据。
-   遵守 API 条款、速率限制、robots 和内容授权。
-   不绕过登录、验证码、付费墙或技术访问控制。
-   对文章和论文仅展示必要元数据与短摘要，链接回原文。
-   记录来源和采集时间；提供纠错/移除联系渠道。
-   商业使用前核实每个数据源的最新许可。
