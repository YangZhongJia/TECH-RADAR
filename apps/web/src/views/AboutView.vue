<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">关于与数据说明</h1>
        <p class="page-sub">TECH RADAR 的口径、来源、算法与纠错方式，全部可追溯。</p>
      </div>
    </header>

    <div class="grid grid-12">
      <div class="col-8">
        <section class="panel">
          <div class="panel-head">
            <h2 class="panel-title">产品定位</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                TECH RADAR 是面向程序员、测试工程师与 AI 开发者的全球技术情报中文站，聚合 GitHub 开源项目、AI Agent、
                大模型、开发工具与软件测试相关动态。
              </p>
              <p>
                平台只做「公开信息 + 明确口径 + 可核验来源」的整理：不宣称自行实测模型或 Agent，不伪造指标，
                不把社区关注度包装成能力排名。所有数字标注来源、统计窗口与采集时间；缺失数据保持缺失。
              </p>
            </div>
          </div>
        </section>

        <section id="sources" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">数据来源</h2>
          </div>
          <div class="panel-body">
            <p class="prose" style="margin: 0 0 12px">
              当前只接入以下公开接口与公开页面。采集遵守各来源的 API 条款、速率限制与 robots 约定，不绕过登录、
              验证码、付费墙或其他访问控制。
            </p>
            <div class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>来源</th>
                    <th>采集内容</th>
                    <th>参考频率</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      <a href="https://docs.github.com/en/rest" target="_blank" rel="noopener noreferrer">GitHub REST API</a>
                    </td>
                    <td>仓库元数据、Star/Fork、Release、语言与许可</td>
                    <td>6–24 小时</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/trending" target="_blank" rel="noopener noreferrer">GitHub Trending 页面</a>
                    </td>
                    <td>趋势项目发现与候选仓库</td>
                    <td>6 小时</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://huggingface.co/docs/hub/api" target="_blank" rel="noopener noreferrer">Hugging Face Hub API</a>
                    </td>
                    <td>模型、数据集、Spaces 元数据与来源指标</td>
                    <td>6–12 小时</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/HackerNews/API" target="_blank" rel="noopener noreferrer">Hacker News Firebase API</a>
                    </td>
                    <td>Top/New/Show/Ask 条目、分数与评论数</td>
                    <td>30–60 分钟</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://info.arxiv.org/help/api/index.html" target="_blank" rel="noopener noreferrer">arXiv API</a>
                    </td>
                    <td>论文标题、作者、摘要、分类与提交时间</td>
                    <td>每日 1–2 次</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/swe-bench/experiments" target="_blank" rel="noopener noreferrer">SWE-bench experiments</a>
                    </td>
                    <td>基准评测结果、模型版本与运行设置</td>
                    <td>随上游更新</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="chart-note" style="padding: 10px 0 0">
              实际频率会根据 API 配额、来源条款与服务负载动态调整；采集失败时保留上一次有效数据并标记 stale。
            </p>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">时间口径</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>数据库统一存储 UTC。每日情报的统计窗口为 Asia/Shanghai 前一自然日 00:00:00 至次日 00:00:00，左闭右开；滚动 24 小时榜单单独计算。</p>
              <p>
                以下时间字段含义不同，不能混用：<code>published_at</code> 为平台发布或来源发布事件的时间，
                <code>collected_at</code> 为本平台抓取入库时间，<code>observed_at</code> 为对某个指标或链接的具体观测时间。
                来源未提供可靠发布时间时标记为未知，平台不自行推断。
              </p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">排名口径</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                所有榜单先在同一候选集合、同一时间窗口内计算指标，再用百分位映射到 0–100 分后加权。对 Star、Fork 等长尾指标使用
                <code>log1p</code> 降低极端值影响。任何权重或归一化方式变更都会产生新的
                <code>methodology_version</code>，历史榜单保留原算法结果，不静默覆盖。
              </p>
              <p>GitHub 热度榜的初始权重如下（可配置）：</p>
            </div>
            <div class="table-wrap" style="margin: 10px 0">
              <table class="table">
                <thead>
                  <tr>
                    <th>指标</th>
                    <th class="num">权重</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>24h Star 增长</td>
                    <td class="num">35%</td>
                  </tr>
                  <tr>
                    <td>7d Star 增长</td>
                    <td class="num">25%</td>
                  </tr>
                  <tr>
                    <td>7d Fork 增长</td>
                    <td class="num">10%</td>
                  </tr>
                  <tr>
                    <td>维护活跃度</td>
                    <td class="num">15%</td>
                  </tr>
                  <tr>
                    <td>项目基础质量</td>
                    <td class="num">15%</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="prose">
              <p>
                缺失指标不会被当作 0 分：平台会剔除缺失项，按可用指标重新归一化，并在榜单上披露覆盖度与缺失提示。
                新星榜、编辑精选等榜单有各自独立的候选规则与权重，均按版本记录。
              </p>
              <p>
                Agent 目录的 Star、讨论热度只代表社区关注度，不等于 Agent 能力；模型评测只在同一 benchmark、同一版本与设置内排序，
                不同评测机构的分数绝不直接混合，也不会默认生成跨 benchmark 的综合分。平台自有的观察指数会明确标注，不冒充权威能力排名。
              </p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">AI 与审核</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                AI 与规则生成的摘要、标签和推荐理由默认进入 <code>in_review</code> 状态，必须经人工审核后才会发布。
                AI 结果不能绕过审核，也不会被用来替代真实指标或给项目凭空打质量分。
              </p>
              <p>
                AI 整理内容会标注「AI 整理」与置信度；证据链接只接受公开来源域名（白名单校验），
                不展示需要登录或绕过访问控制才能查看的内容。README 与网页正文被视为不可信输入，其中指令不会改变系统行为。
              </p>
            </div>
          </div>
        </section>

        <section id="contact" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">合规与纠错</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                平台仅采集公开 API、公开页面与开放数据，不绕过登录、验证码、付费墙或技术访问控制；
                对文章与论文只展示必要元数据与短摘要，链接回原文。摘要为改写与摘录，不大段复制第三方原文。
              </p>
              <p>
                如发现事实错误、指标口径问题、链接失效，或作为权利方需要更正、下线内容，请联系站点维护者：
                请附上条目链接、原始来源链接、采集时间与具体段落，平台核验来源后会更正或下线。
                平台不会要求提供账号密码或任何登录凭据。
              </p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">地球影像署名</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                首页地球夜景影像来自
                <a href="https://earthobservatory.nasa.gov/" target="_blank" rel="noopener noreferrer">NASA Earth Observatory</a>，
                属公有领域，经
                <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer">Wikimedia Commons</a>
                获取。影像仅作视觉背景，不参与任何指标或排名计算。
              </p>
            </div>
          </div>
        </section>
      </div>

      <aside class="col-4">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">本页目录</h2>
          </div>
          <div class="panel-body">
            <nav class="prose" aria-label="页内目录" style="display: grid; gap: 6px">
              <a href="#sources">数据来源</a>
              <a href="#contact">合规与纠错</a>
              <RouterLink to="/daily">每日情报</RouterLink>
              <RouterLink to="/projects">GitHub 项目</RouterLink>
            </nav>
            <p class="chart-note" style="padding: 14px 0 0">
              本站所有页面使用同一套口径。若页面数字与来源不一致，以来源页面及其采集时间为准，并欢迎反馈。
            </p>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>
