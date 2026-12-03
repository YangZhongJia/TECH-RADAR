<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { t } from '@/utils/i18n'

// Published in the crawler User-Agent and here; keep the two in sync.
const CONTACT_EMAIL = '1149332586@qq.com'
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('about.title') }}</h1>
        <p class="page-sub">{{ t('about.subtitle') }}</p>
      </div>
    </header>

    <div class="grid grid-12">
      <div class="col-8">
        <section class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.positioningTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                {{ t('about.p1') }}
              </p>
              <p>
                {{ t('about.p2') }}
              </p>
            </div>
          </div>
        </section>

        <section id="sources" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.sourcesTitle') }}</h2>
          </div>
          <div class="panel-body">
            <p class="prose" style="margin: 0 0 12px">
              {{ t('about.sourcesP1') }}
            </p>
            <div class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>{{ t('method.colSource') }}</th>
                    <th>{{ t('method.colContent') }}</th>
                    <th>{{ t('about.colFrequency') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      <a href="https://docs.github.com/en/rest" target="_blank" rel="noopener noreferrer">GitHub REST API</a>
                    </td>
                    <td>{{ t('about.r1content') }}</td>
                    <td>{{ t('about.r1freq') }}</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/trending" target="_blank" rel="noopener noreferrer">GitHub {{ t('method.trendingPage') }}</a>
                    </td>
                    <td>{{ t('about.r2content') }}</td>
                    <td>{{ t('about.r2freq') }}</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://huggingface.co/docs/hub/api" target="_blank" rel="noopener noreferrer">Hugging Face Hub API</a>
                    </td>
                    <td>{{ t('about.r3content') }}</td>
                    <td>{{ t('about.r3freq') }}</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/HackerNews/API" target="_blank" rel="noopener noreferrer">Hacker News Firebase API</a>
                    </td>
                    <td>{{ t('about.r4content') }}</td>
                    <td>{{ t('about.r4freq') }}</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://info.arxiv.org/help/api/index.html" target="_blank" rel="noopener noreferrer">arXiv API</a>
                    </td>
                    <td>{{ t('about.r5content') }}</td>
                    <td>{{ t('about.r5freq') }}</td>
                  </tr>
                  <tr>
                    <td>
                      <a href="https://github.com/swe-bench/experiments" target="_blank" rel="noopener noreferrer">SWE-bench experiments</a>
                    </td>
                    <td>{{ t('about.r6content') }}</td>
                    <td>{{ t('about.r6freq') }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="chart-note" style="padding: 10px 0 0">
              {{ t('about.sourcesNote') }}
            </p>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.timeTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>{{ t('about.timeP1') }}</p>
              <p>
                {{ t('about.timeP2a') }}<code>published_at</code>{{ t('about.timeP2b') }}<code>collected_at</code>{{ t('about.timeP2c') }}<code>observed_at</code>{{ t('about.timeP2d') }}
              </p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.rankTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>{{ t('about.rankP2') }}</p>
              <p>{{ t('about.rankP3') }}</p>
              <p>{{ t('about.rankP4') }}</p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.aiTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                {{ t('about.aiP1a') }}<code>in_review</code>{{ t('about.aiP1b') }}
              </p>
              <p>
                {{ t('about.aiP2') }}
              </p>
            </div>
          </div>
        </section>

        <section id="terms" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.termsTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>{{ t('about.termsP1') }}</p>
              <p>{{ t('about.termsP2') }}</p>
            </div>
          </div>
        </section>

        <section id="privacy" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.privacyTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>{{ t('about.privacyP1') }}</p>
              <p>{{ t('about.privacyP2') }}</p>
            </div>
          </div>
        </section>

        <section id="contact" class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.complianceTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                {{ t('about.complianceP1') }}
              </p>
              <p>
                {{ t('about.complianceP2') }}
              </p>
              <p class="contact-line">
                {{ t('about.complianceEmailLabel') }}：
                <a :href="`mailto:${CONTACT_EMAIL}`">{{ CONTACT_EMAIL }}</a>
              </p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.creditTitle') }}</h2>
          </div>
          <div class="panel-body">
            <div class="prose">
              <p>
                {{ t('about.creditA') }}
                <a href="https://earthobservatory.nasa.gov/" target="_blank" rel="noopener noreferrer">NASA Earth Observatory</a>{{ t('about.creditB') }}
                <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer">Wikimedia Commons</a>{{ t('about.creditC') }}
              </p>
            </div>
          </div>
        </section>
      </div>

      <aside class="col-4">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('about.tocTitle') }}</h2>
          </div>
          <div class="panel-body">
            <nav class="prose" :aria-label="t('about.tocLabel')" style="display: grid; gap: 6px">
              <a href="#sources">{{ t('method.tocSources') }}</a>
              <a href="#contact">{{ t('method.tocCompliance') }}</a>
              <RouterLink to="/daily">{{ t('nav.daily') }}</RouterLink>
              <RouterLink to="/projects">{{ t('nav.projects') }}</RouterLink>
            </nav>
            <p class="chart-note" style="padding: 14px 0 0">
              {{ t('about.tocNote') }}
            </p>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>
