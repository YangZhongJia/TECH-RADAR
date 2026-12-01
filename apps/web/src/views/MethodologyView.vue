<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { t } from '@/utils/i18n'
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('method.title') }}</h1>
        <p class="page-sub">
          {{ t('method.subtitle') }}
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">{{ t('common.viewRankings') }}</RouterLink>
    </header>

    <nav class="panel" style="margin-bottom: var(--gap)" :aria-label="t('method.tocLabel')">
      <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 16px">
        <a class="inline-link" href="#sources">{{ t('method.tocSources') }}</a>
        <a class="inline-link" href="#time">{{ t('method.tocTime') }}</a>
        <a class="inline-link" href="#ranking">{{ t('method.tocRanking') }}</a>
        <a class="inline-link" href="#growth">{{ t('method.tocGrowth') }}</a>
        <a class="inline-link" href="#agents">{{ t('method.tocAgents') }}</a>
        <a class="inline-link" href="#review">{{ t('method.tocReview') }}</a>
        <a class="inline-link" href="#compliance">{{ t('method.tocCompliance') }}</a>
        <a class="inline-link" href="#compare">{{ t('method.tocCompare') }}</a>
      </div>
    </nav>

    <section id="sources" class="panel">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.sourcesTitle') }}</h2>
      </div>
      <div class="panel-body">
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>{{ t('method.colSource') }}</th>
                <th>{{ t('method.colContent') }}</th>
                <th>{{ t('method.colFrequency') }}</th>
                <th>{{ t('method.colBoundary') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <a href="https://docs.github.com/en/rest" target="_blank" rel="noopener noreferrer">GitHub REST API</a>
                  {{ t('method.and') }} <a href="https://github.com/trending" target="_blank" rel="noopener noreferrer">{{ t('method.trendingPage') }}</a>
                </td>
                <td>{{ t('method.r1content') }}</td>
                <td>{{ t('method.r1freq') }}</td>
                <td>{{ t('method.r1boundary') }}</td>
              </tr>
              <tr>
                <td>
                  <a href="https://huggingface.co/docs/hub/api" target="_blank" rel="noopener noreferrer">Hugging Face Hub API</a>
                </td>
                <td>{{ t('method.r2content') }}</td>
                <td>{{ t('method.r2freq') }}</td>
                <td>{{ t('method.r2boundary') }}</td>
              </tr>
              <tr>
                <td>
                  <a href="https://github.com/HackerNews/API" target="_blank" rel="noopener noreferrer">Hacker News Firebase API</a>
                </td>
                <td>{{ t('method.r3content') }}</td>
                <td>{{ t('method.r3freq') }}</td>
                <td>{{ t('method.r3boundary') }}</td>
              </tr>
              <tr>
                <td>
                  <a href="https://info.arxiv.org/help/api/index.html" target="_blank" rel="noopener noreferrer">arXiv API</a>
                </td>
                <td>{{ t('method.r4content') }}</td>
                <td>{{ t('method.r4freq') }}</td>
                <td>{{ t('method.r4boundary') }}</td>
              </tr>
              <tr>
                <td>
                  <a href="https://github.com/swe-bench/experiments" target="_blank" rel="noopener noreferrer">SWE-bench Verified</a>
                </td>
                <td>{{ t('method.r5content') }}</td>
                <td>{{ t('method.r5freq') }}</td>
                <td>{{ t('method.r5boundary') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="chart-note" style="padding-top: 10px">
          {{ t('method.sourcesNote') }}
        </p>
      </div>
    </section>

    <section id="time" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.timeTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.timeP1') }}
        </p>
        <p>{{ t('method.timeP2') }}</p>
        <ul>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">published_at</span>{{ t('method.timeLi1') }}
          </li>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">collected_at</span>{{ t('method.timeLi2') }}
          </li>
          <li>
            <span style="font-family: var(--font-mono); font-size: 12px">observed_at</span>{{ t('method.timeLi3') }}
          </li>
        </ul>
        <p>
          {{ t('method.timeP3') }}
        </p>
      </div>
    </section>

    <section id="ranking" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.rankingTitle') }}</h2>
      </div>
      <div class="panel-body">
        <div class="prose">
          <p>
            {{ t('method.rankP1a') }}<span style="font-family: var(--font-mono); font-size: 12px">log1p</span>{{ t('method.rankP1b') }}
          </p>
          <p>
            {{ t('method.rankP2a') }}<span style="font-family: var(--font-mono); font-size: 12px">methodology_version = v1</span>{{ t('method.rankP2b') }}
          </p>
        </div>
        <div class="table-wrap" style="margin-top: 12px">
          <table class="table">
            <thead>
              <tr>
                <th>{{ t('method.colRanking') }}</th>
                <th>{{ t('method.colMetric') }}</th>
                <th class="num">{{ t('method.colWeight') }}</th>
                <th>{{ t('method.colNote') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td rowspan="5">{{ t('method.rankHeat') }}</td>
                <td>{{ t('metric.m24') }}</td>
                <td class="num">35%</td>
                <td>{{ t('method.nHeat24') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.m7') }}</td>
                <td class="num">25%</td>
                <td>{{ t('method.nRoll7') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.m7fork') }}</td>
                <td class="num">10%</td>
                <td>{{ t('method.nSameAsStars') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.maintenance') }}</td>
                <td class="num">15%</td>
                <td>{{ t('method.nMaintenance') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.quality') }}</td>
                <td class="num">15%</td>
                <td>{{ t('method.nQuality') }}</td>
              </tr>

              <tr>
                <td rowspan="4">{{ t('method.rankWeek') }}</td>
                <td>{{ t('metric.m7') }}</td>
                <td class="num">45%</td>
                <td>{{ t('method.nWeekWindow') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.m30') }}</td>
                <td class="num">20%</td>
                <td>{{ t('method.nFilterNoise') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.maintenance') }}</td>
                <td class="num">20%</td>
                <td>{{ t('method.nActiveSignals') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.quality') }}</td>
                <td class="num">15%</td>
                <td>{{ t('method.nRuleScored') }}</td>
              </tr>

              <tr>
                <td rowspan="4">{{ t('method.rankNew') }}</td>
                <td>{{ t('metric.m24') }}</td>
                <td class="num">40%</td>
                <td>{{ t('method.nNewCandidate') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.m7') }}</td>
                <td class="num">30%</td>
                <td>{{ t('method.nTwoSnapshots') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.m7fork') }}</td>
                <td class="num">10%</td>
                <td>{{ t('method.nSameAsAbove') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.maintenanceQuality') }}</td>
                <td class="num">20%</td>
                <td>{{ t('method.nAntiOld') }}</td>
              </tr>

              <tr>
                <td rowspan="3">{{ t('method.rankStars') }}</td>
                <td>{{ t('metric.starScale') }}</td>
                <td class="num">70%</td>
                <td>{{ t('method.nPopularity') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.forkScale') }}</td>
                <td class="num">15%</td>
                <td>{{ t('method.nSameWindow') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.quality') }}</td>
                <td class="num">15%</td>
                <td>{{ t('method.nRuleScored') }}</td>
              </tr>

              <tr>
                <td>{{ t('method.rankAgent') }}</td>
                <td>{{ t('metric.heat') }}</td>
                <td class="num">100%</td>
                <td>{{ t('method.nAgentHeat') }}</td>
              </tr>
              <tr>
                <td rowspan="2">{{ t('method.rankModel') }}</td>
                <td>{{ t('metric.likes') }}</td>
                <td class="num">50%</td>
                <td>{{ t('method.nPublicMetric') }}</td>
              </tr>
              <tr>
                <td>{{ t('metric.downloads') }}</td>
                <td class="num">50%</td>
                <td>{{ t('method.nNotCapability') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="chart-note" style="padding-top: 10px">
          {{ t('method.rankNote') }}
        </p>
      </div>
    </section>

    <section id="growth" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.growthTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.growthP1a') }}<span style="font-family: var(--font-mono); font-size: 12px">{{ t('method.formulaDelta') }}</span>{{ t('method.growthP1b') }}
        </p>
        <ul>
          <li>{{ t('method.growthLi1') }}</li>
          <li>{{ t('method.growthLi2') }}</li>
          <li>{{ t('method.growthLi3') }}</li>
          <li>{{ t('method.growthLi4') }}</li>
        </ul>
      </div>
    </section>

    <section id="agents" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.agentsTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.agentsP1') }}
        </p>
        <ul>
          <li>{{ t('method.agentsLi1') }}</li>
          <li>{{ t('method.agentsLi2') }}</li>
          <li>{{ t('method.agentsLi3') }}</li>
          <li>{{ t('method.agentsLi4') }}</li>
          <li>{{ t('method.agentsLi5') }}</li>
        </ul>
      </div>
    </section>

    <section id="review" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.reviewTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.reviewP1a') }}<span style="font-family: var(--font-mono); font-size: 12px">in_review</span>{{ t('method.reviewP1b') }}
        </p>
        <ul>
          <li>{{ t('method.reviewLi1') }}</li>
          <li>{{ t('method.reviewLi2') }}</li>
          <li>{{ t('method.reviewLi3') }}</li>
          <li>{{ t('method.reviewLi4') }}</li>
        </ul>
      </div>
    </section>

    <section id="compliance" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.complianceTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.complianceP1') }}
        </p>
        <ul>
          <li>{{ t('method.complianceLi1') }}</li>
          <li>{{ t('method.complianceLi2') }}</li>
          <li>{{ t('method.complianceLi3a') }}
            <RouterLink class="inline-link" to="/about">{{ t('about.title') }}</RouterLink>{{ t('method.complianceLi3b') }}</li>
          <li>{{ t('method.complianceLi4') }}</li>
        </ul>
      </div>
    </section>

    <section id="topics" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.topicsTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.topicsP1') }}
        </p>
      </div>
    </section>

    <section id="compare" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('method.compareTitle') }}</h2>
      </div>
      <div class="panel-body prose">
        <p>
          {{ t('method.compareP1') }}
        </p>
        <p>
          {{ t('method.compareP2') }}
        </p>
      </div>
    </section>

    <p class="chart-note" style="padding-top: 14px">
      {{ t('method.footerPre') }}<RouterLink class="inline-link" to="/about">{{ t('method.footerLink') }}</RouterLink>{{ t('method.footerPost') }}
    </p>
  </div>
</template>
