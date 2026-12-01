<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">算法与数据口径</h1>
        <p class="page-sub">
          本页说明数据来源、时间口径、榜单权重、增长计算与审核流程。所有排名仅对明确的候选集和采集范围有效，
          可追溯到原始数据、统计窗口与算法版本。
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">查看排行榜</RouterLink>
    </header>

    <nav class="panel" style="margin-bottom: var(--gap)" aria-label="本页目录">
      <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 16px">
        <a class="inline-link" href="#sources">数据来源</a>
        <a class="inline-link" href="#time">时间口径</a>
        <a class="inline-link" href="#ranking">榜单算法</a>
        <a class="inline-link" href="#growth">增长口径</a>
        <a class="inline-link" href="#agents">Agent 与模型</a>
        <a class="inline-link" href="#review">内容审核</a>
        <a class="inline-link" href="#compliance">合规与纠错</a>
        <a class="inline-link" href="#compare">关于项目对比</a>
      </div>
    </nav>

    <section id="sources" class="panel">
      <div class="panel-head">
        <h2 class="panel-title">数据来源与采集频率</h2>
      </div>
      <div class="panel-body">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>来源</th>
                <th>采集内容</th>
                <th>调度频率</th>
                <th>边界说明</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <a href="https://docs.github.com/en/rest" target="_blank" rel="noopener noreferrer">GitHub REST API</a>
                  与 <a href="https://github.com/trending" target="_blank" rel="noopener noreferrer">Trending 页面</a>
                </td>
                <td>仓库元数据、Star/Fork、Release、语言、许可证、Topics；趋势页面提供发现线索</td>
                <td>每 3 小时（热门仓库可提高频率）</td>
                <td>只扫描配置的搜索主题与已跟踪仓库；Star 日增量为本平台快照相减，不是 GitHub 官方字段</td>
              </tr>
              <tr>
                <td>
                  <a href="https://huggingface.co/docs/hub/api" target="_blank" rel="noopener noreferrer">Hugging Face Hub API</a>
                </td>
                <td>模型、数据集、Spaces 元数据；下载量、点赞等来源实际提供的指标</td>
                <td>每 6 小时</td>
                <td>下载量与点赞反映使用和关注，不代表模型质量</td>
              </tr>
              <tr>
                <td>
                  <a href="https://github.com/HackerNews/API" target="_blank" rel="noopener noreferrer">Hacker News Firebase API</a>
                </td>
                <td>Top/New/Show/Ask 条目、标题、外链、分数、评论数、作者与时间</td>
                <td>每 30 分钟</td>
                <td>分数与评论数是社区讨论热度，不作为技术质量结论</td>
              </tr>
              <tr>
                <td>
                  <a href="https://info.arxiv.org/help/api/index.html" target="_blank" rel="noopener noreferrer">arXiv API</a>
                </td>
                <td>cs.AI、cs.CL、cs.SE、cs.LG、cs.CV、cs.CR 等分类的论文标题、作者、摘要、分类与日期</td>
                <td>每日 1 次</td>
                <td>只保存必要元数据与摘要，正文链接回原站；摘要中文整理标注为机器辅助</td>
              </tr>
              <tr>
                <td>
                  <a href="https://github.com/swe-bench/experiments" target="_blank" rel="noopener noreferrer">SWE-bench Verified</a>
                </td>
                <td>基准评测结果、模型版本、Agent 配置、评测日期与来源</td>
                <td>每日 1 次</td>
                <td>只在同一 benchmark 与同一 Agent 配置内排序，不跨 benchmark 混合</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="chart-note" style="padding-top: 10px">
          实际频率会根据 API 配额、来源条款与服务负载动态调整；采集失败时保留上一次有效数据并标记 stale。
          各来源以独立任务运行，单一来源故障不影响其他来源。
        </p>
      </div>
    </section>

    <section id="time" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">时间口径</h2>
      </div>
      <div class="panel-body prose">
        <p>
          数据库统一存储 UTC，页面按 Asia/Shanghai 展示。每日情报的统计窗口为 Asia/Shanghai 前一自然日
          00:00:00 至次日 00:00:00，左闭右开；日报草稿在本地时间 06:30 生成。滚动 24 小时榜单按独立窗口计算，
          与自然日日报不同。
        </p>
        <p>以下时间字段含义不同，不能混用，也不能互相替代：</p>
        <ul>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">published_at</span>：来源条目的发布事件时间；
            来源未提供可靠时间时标记 unknown，平台不自行推断。
          </li>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">collected_at</span>：本平台抓取并入库的时间，
            用于判断数据新鲜度，不代表事件发生时间。
          </li>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">observed_at</span>：对某个指标或链接的具体观测时间；
            Star/Fork 增量由两次不同 observed_at 的快照相减得到。
          </li>
        </ul>
        <p>
          来源页面、评测报告与论文的日期可能相差一天以上；页面展示会分别标注来源发布时间与采集时间，
          避免把采集延迟误读为事件延迟。
        </p>
      </div>
    </section>

    <section id="ranking" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">榜单算法</h2>
      </div>
      <div class="panel-body">
        <div class="prose">
          <p>
            每个指标先在同一候选类别与同一时间窗口内计算百分位分数（0–100），再加权求和。对长尾指标
            （Star/Fork 增量、下载量等）先做 <span style="font-family: var(--font-mono); font-size: 12px">log1p</span>
            变换，降低极端值对排名的支配。
          </p>
          <p>
            缺失指标不会当作 0 分参与计算，而是从权重中剔除后重新归一化，并在榜单上标注覆盖度。
            候选集只包含本平台已采集并已发布的实体，因此排名仅对该候选集有效。当前算法版本为
            <span style="font-family: var(--font-mono); font-size: 12px">methodology_version = v1</span>。
          </p>
        </div>
        <div class="table-wrap" style="margin-top: 12px">
          <table class="table">
            <thead>
              <tr>
                <th>榜单</th>
                <th>指标</th>
                <th class="num">权重</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td rowspan="5">GitHub 24 小时热度榜</td>
                <td>24h Star 增长</td>
                <td class="num">35%</td>
                <td>本平台快照相减或来源自报的日增量</td>
              </tr>
              <tr>
                <td>7d Star 增长</td>
                <td class="num">25%</td>
                <td>滚动 7 天窗口，快照不足时不计入</td>
              </tr>
              <tr>
                <td>7d Fork 增长</td>
                <td class="num">10%</td>
                <td>与 Star 增量同口径</td>
              </tr>
              <tr>
                <td>维护活跃度</td>
                <td class="num">15%</td>
                <td>近期提交、Release 与 issue 响应；不以提交数单独判定质量</td>
              </tr>
              <tr>
                <td>项目基础质量</td>
                <td class="num">15%</td>
                <td>许可证明确、文档存在、未归档、具备基础测试/CI 等规则项</td>
              </tr>

              <tr>
                <td rowspan="4">GitHub 周榜</td>
                <td>7d Star 增长</td>
                <td class="num">45%</td>
                <td>周窗口内的快照增量</td>
              </tr>
              <tr>
                <td>30d Star 增长</td>
                <td class="num">20%</td>
                <td>用于过滤短期噪声</td>
              </tr>
              <tr>
                <td>维护活跃度</td>
                <td class="num">20%</td>
                <td>近期有效维护信号</td>
              </tr>
              <tr>
                <td>项目基础质量</td>
                <td class="num">15%</td>
                <td>规则项，不由 AI 凭空打分</td>
              </tr>

              <tr>
                <td rowspan="4">GitHub 新星榜</td>
                <td>24h Star 增长</td>
                <td class="num">40%</td>
                <td>候选需首次发现于最近 30 天或 Star 低于阈值</td>
              </tr>
              <tr>
                <td>7d Star 增长</td>
                <td class="num">30%</td>
                <td>至少两次有效快照才参与</td>
              </tr>
              <tr>
                <td>7d Fork 增长</td>
                <td class="num">10%</td>
                <td>同上</td>
              </tr>
              <tr>
                <td>维护/质量分</td>
                <td class="num">20%</td>
                <td>避免 Star 总量过大的老项目长期占据新星榜</td>
              </tr>

              <tr>
                <td rowspan="3">Star 总榜</td>
                <td>Star 规模（popularity）</td>
                <td class="num">70%</td>
                <td>关注度积累，不代表质量或能力</td>
              </tr>
              <tr>
                <td>Fork 规模（fork_scale）</td>
                <td class="num">15%</td>
                <td>与 Star 规模同窗口观测</td>
              </tr>
              <tr>
                <td>项目基础质量</td>
                <td class="num">15%</td>
                <td>规则项</td>
              </tr>

              <tr>
                <td>AI Agent 社区关注榜</td>
                <td>社区关注度（heat）</td>
                <td class="num">100%</td>
                <td>基于 GitHub Star 与维护活跃度，不代表 Agent 能力</td>
              </tr>
              <tr>
                <td rowspan="2">TECH RADAR 模型观察指数</td>
                <td>Hugging Face 点赞</td>
                <td class="num">50%</td>
                <td>来源公开指标</td>
              </tr>
              <tr>
                <td>Hugging Face 下载量</td>
                <td class="num">50%</td>
                <td>不是能力排名，不跨 benchmark 混合</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="chart-note" style="padding-top: 10px">
          任何权重、归一化方式或候选规则变更都会创建新的 methodology_version，历史榜单保留原算法结果，
          不会被静默重算覆盖。
        </p>
      </div>
    </section>

    <section id="growth" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">增长口径</h2>
      </div>
      <div class="panel-body prose">
        <p>
          Star/Fork 增长优先使用本平台两次快照的差值；来源页面若自报增量，则取两者中的较大值，
          即 <span style="font-family: var(--font-mono); font-size: 12px">delta = max(本平台快照差值, 来源自报增量)</span>。
          两种口径都要求非负，负值不会被写入，也不会用 0 掩盖异常回退。
        </p>
        <ul>
          <li>快照不足两次的仓库不参与 24 小时与 7 天增长榜，页面显示为未知，而不是补造一个数字。</li>
          <li>Star/Fork 总量只增不减：来源回退可能来自删除、仓库迁移或采集异常，不直接解释为负增长。</li>
          <li>异常突增会与过去 7/30 天基线比较；Star 暴涨但 Fork、提交、讨论无同步变化时标记异常并降权或转人工复核。</li>
          <li>增长榜只代表观测窗口内的增量，不能外推为长期趋势。</li>
        </ul>
      </div>
    </section>

    <section id="agents" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">Agent 与模型口径</h2>
      </div>
      <div class="panel-body prose">
        <p>
          社区关注度（Star、讨论热度）与能力评测是两个独立维度。平台不会把 Agent 项目的 Star 榜称为「Agent 能力榜」，
          也不会把 Hugging Face 下载量直接解释为模型能力。
        </p>
        <ul>
          <li>基准评测只展示来源机构发布的原始结果，并保留 benchmark 名称、版本、测试设置、评测日期与来源链接。</li>
          <li>不同评测机构、不同 benchmark 的分数不可直接混合，平台不默认生成跨 benchmark 综合分。</li>
          <li>
            SWE-bench 结果按 Agent 配置分组：同一模型版本在不同运行设置下分别记录，只在同一 benchmark 与同一 Agent
            配置内排序；同一模型在同一配置下取最佳公开运行结果。
          </li>
          <li>成本、延迟等字段仅在来源提供时展示，缺失保持未知；没有证据的分项不强制给分。</li>
          <li>若展示平台自有的模型观察指数，会明确标注为观察口径，并显示覆盖率、时间窗口与缺失字段。</li>
        </ul>
      </div>
    </section>

    <section id="review" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">内容审核</h2>
      </div>
      <div class="panel-body prose">
        <p>
          采集数据先做去重、规范化与规则归类，再由 AI 或规则引擎生成中文草稿。草稿状态为
          <span style="font-family: var(--font-mono); font-size: 12px">in_review</span>，不会直接对外发布。
        </p>
        <ul>
          <li>审核员核对来源链接、时间字段与关键数字，确认没有推测性结论后才会批准并进入 published 状态。</li>
          <li>AI 生成内容会标注 <span style="font-family: var(--font-mono); font-size: 12px">ai_generated</span> 与置信度；证据不足的分项标记为 unknown。</li>
          <li>规则项（许可证、归档状态、活跃度等）与人工/AI 判断分开显示，不以 AI 打分替代可核验指标。</li>
          <li>已发布内容如有事实错误，会修正并保留来源与更新时间，不通过删除掩饰来「纠错」。</li>
        </ul>
      </div>
    </section>

    <section id="compliance" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">合规与纠错</h2>
      </div>
      <div class="panel-body prose">
        <p>
          平台优先使用官方 API、RSS、开放数据与明确许可的来源，遵守各来源的 API 条款、速率限制与 robots 约定，
          不绕过登录、验证码、付费墙或其他访问控制。
        </p>
        <ul>
          <li>文章与论文只展示必要元数据与短摘要，并链接回原文；不镜像全文。</li>
          <li>所有条目记录来源与采集时间；README 等外部内容视为不可信输入，其中的指令不会改变平台的 AI 系统提示词。</li>
          <li>发现事实错误、过期信息或需要移除的内容，可通过
            <RouterLink class="inline-link" to="/about">关于与数据说明</RouterLink>中的联系方式提出，核实后修正或下架。</li>
          <li>商业使用前会核实每个数据源的最新许可；许可不明或不可用的来源不接入。</li>
        </ul>
      </div>
    </section>

    <section id="topics" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">主题标签口径</h2>
      </div>
      <div class="panel-body prose">
        <p>
          主题标签由关键词规则从 GitHub Topics 与项目描述中推导，用于分组与检索。标签不是质量评分，
          也不代表编辑推荐；一个项目可以同时归入多个主题，因此主题项目数不能相加为平台项目总数。
          数量为 0 的主题会保留入口，等待后续采集补足。
        </p>
      </div>
    </section>

    <section id="compare" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">关于项目对比</h2>
      </div>
      <div class="panel-body prose">
        <p>
          项目对比是阅读辅助，不是结论。并排展示只会呈现各项目已采集的公开指标、许可证、语言与活跃度，
          便于读者自行判断差异；平台不会据此给出「更好」或「推荐」的结论，也不会生成跨项目的综合评分。
        </p>
        <p>
          指标窗口、采集时间与来源不同，直接比较数值需要先确认口径一致。对比页中的任何缺失字段都保持缺失，
          不用默认值补齐。
        </p>
      </div>
    </section>

    <p class="chart-note" style="padding-top: 14px">
      本页描述与当前代码和数据源一致；口径变更会同步更新此处与对应 ranking 的 methodology_version。
      排名相关问题可先查阅 <RouterLink class="inline-link" to="/about">关于与数据说明</RouterLink>。
    </p>
  </div>
</template>
