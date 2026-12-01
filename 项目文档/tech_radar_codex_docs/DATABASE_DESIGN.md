# TECH RADAR --- 数据库设计

数据库：PostgreSQL。主键建议 UUID；时间统一 `timestamptz`，保存
UTC。所有表包含 `created_at`、`updated_at`（适用时）。

## 1. 核心实体

### data_sources

-   id UUID PK
-   key VARCHAR(50) UNIQUE：github、huggingface、hackernews、arxiv
-   name VARCHAR(120)
-   base_url TEXT
-   source_type VARCHAR(30)
-   enabled BOOLEAN
-   config JSONB（不存秘密）
-   rate_limit_state JSONB
-   last_success_at TIMESTAMPTZ NULL
-   last_error_at TIMESTAMPTZ NULL
-   last_error TEXT NULL

### raw_items

-   id UUID PK
-   source_id UUID FK
-   external_id VARCHAR(255)
-   item_type VARCHAR(50)
-   canonical_url TEXT
-   payload JSONB
-   payload_hash CHAR(64)
-   published_at TIMESTAMPTZ NULL
-   fetched_at TIMESTAMPTZ
-   processing_status VARCHAR(30)
-   UNIQUE(source_id, external_id)

### projects

-   id UUID PK
-   source_id UUID FK NULL
-   external_id VARCHAR(255) NULL
-   full_name VARCHAR(255) UNIQUE（GitHub owner/repo）
-   slug VARCHAR(255) UNIQUE
-   name VARCHAR(255)
-   owner VARCHAR(255)
-   description_original TEXT
-   description_zh TEXT NULL
-   homepage_url TEXT NULL
-   repository_url TEXT
-   license_spdx VARCHAR(100) NULL
-   primary_language VARCHAR(100) NULL
-   topics JSONB
-   category_key VARCHAR(80) NULL
-   first_seen_at TIMESTAMPTZ
-   last_seen_at TIMESTAMPTZ
-   archived BOOLEAN DEFAULT FALSE
-   content_status VARCHAR(30) DEFAULT 'discovered'

### project_snapshots

-   id BIGSERIAL PK
-   project_id UUID FK
-   observed_at TIMESTAMPTZ
-   stars BIGINT
-   forks BIGINT
-   open_issues BIGINT
-   watchers BIGINT NULL
-   default_branch VARCHAR(255) NULL
-   pushed_at TIMESTAMPTZ NULL
-   UNIQUE(project_id, observed_at)

### project_releases

-   id UUID PK
-   project_id UUID FK
-   external_id VARCHAR(255)
-   tag_name VARCHAR(255)
-   title TEXT
-   body TEXT
-   published_at TIMESTAMPTZ NULL
-   html_url TEXT
-   UNIQUE(project_id, external_id)

### categories

-   id UUID PK
-   key VARCHAR(80) UNIQUE
-   name_zh VARCHAR(100)
-   name_en VARCHAR(100)
-   parent_id UUID NULL
-   description TEXT

### project_category_links

-   project_id UUID FK
-   category_id UUID FK
-   confidence NUMERIC(5,4)
-   assigned_by VARCHAR(30) \# rule, ai, human
-   PRIMARY KEY(project_id, category_id)

### project_analyses

-   id UUID PK
-   project_id UUID FK
-   language VARCHAR(10) DEFAULT 'zh-CN'
-   prompt_version VARCHAR(50)
-   model_provider VARCHAR(80)
-   model_name VARCHAR(120)
-   summary TEXT
-   problem_solved TEXT
-   key_features JSONB
-   target_users JSONB
-   strengths JSONB
-   limitations JSONB
-   recommendation_label VARCHAR(40)
-   evidence JSONB
-   confidence NUMERIC(5,4)
-   status VARCHAR(30)
-   created_at TIMESTAMPTZ
-   UNIQUE(project_id, prompt_version, language, payload_hash)

### models

-   id UUID PK
-   provider VARCHAR(120)
-   model_key VARCHAR(255) UNIQUE
-   display_name VARCHAR(255)
-   release_date DATE NULL
-   model_family VARCHAR(120) NULL
-   open_weights BOOLEAN NULL
-   license_name VARCHAR(255) NULL
-   official_url TEXT
-   model_card_url TEXT NULL
-   first_seen_at TIMESTAMPTZ
-   last_seen_at TIMESTAMPTZ

### benchmarks

-   id UUID PK
-   key VARCHAR(120) UNIQUE
-   name VARCHAR(255)
-   domain VARCHAR(100)
-   publisher VARCHAR(255)
-   methodology_url TEXT
-   score_direction VARCHAR(20) \# higher/lower
-   description TEXT

### model_benchmark_results

-   id UUID PK
-   model_id UUID FK
-   benchmark_id UUID FK
-   model_version VARCHAR(255)
-   score NUMERIC(14,6)
-   score_unit VARCHAR(50)
-   rank INTEGER NULL
-   sample_size INTEGER NULL
-   evaluated_at TIMESTAMPTZ
-   source_url TEXT
-   source_snapshot JSONB
-   UNIQUE(model_id, benchmark_id, model_version, evaluated_at,
    source_url)

### agents

-   id UUID PK
-   name VARCHAR(255)
-   slug VARCHAR(255) UNIQUE
-   agent_type VARCHAR(80)
-   repository_url TEXT NULL
-   official_url TEXT NULL
-   underlying_model TEXT NULL
-   description_zh TEXT
-   first_seen_at TIMESTAMPTZ
-   status VARCHAR(30)

### agent_evaluations

-   id UUID PK
-   agent_id UUID FK
-   benchmark_id UUID FK
-   agent_version VARCHAR(255)
-   model_version VARCHAR(255)
-   score NUMERIC(14,6)
-   success_rate NUMERIC(8,5) NULL
-   cost_usd NUMERIC(14,6) NULL
-   latency_ms NUMERIC(14,3) NULL
-   environment JSONB
-   evaluated_at TIMESTAMPTZ
-   source_url TEXT
-   reproducible BOOLEAN DEFAULT FALSE

### articles

-   id UUID PK
-   source_id UUID FK
-   external_id VARCHAR(255)
-   title_original TEXT
-   title_zh TEXT
-   summary_zh TEXT
-   canonical_url TEXT
-   author TEXT NULL
-   published_at TIMESTAMPTZ NULL
-   category_key VARCHAR(80)
-   content_status VARCHAR(30)
-   UNIQUE(source_id, external_id)

### daily_reports

-   id UUID PK
-   report_date DATE UNIQUE
-   timezone VARCHAR(50) DEFAULT 'Asia/Shanghai'
-   title VARCHAR(255)
-   intro TEXT
-   highlights JSONB
-   status VARCHAR(30) \# draft, in_review, published
-   generated_at TIMESTAMPTZ
-   reviewed_by UUID NULL
-   published_at TIMESTAMPTZ NULL

### daily_report_items

-   report_id UUID FK
-   item_type VARCHAR(30)
-   item_id UUID
-   section_key VARCHAR(80)
-   sort_order INTEGER
-   editorial_note TEXT NULL
-   PRIMARY KEY(report_id, item_type, item_id)

### ranking_definitions

-   id UUID PK
-   key VARCHAR(100) UNIQUE
-   name VARCHAR(255)
-   entity_type VARCHAR(40)
-   methodology_version VARCHAR(50)
-   window_key VARCHAR(30)
-   weights JSONB
-   enabled BOOLEAN

### ranking_entries

-   id BIGSERIAL PK
-   ranking_id UUID FK
-   entity_type VARCHAR(40)
-   entity_id UUID
-   rank INTEGER
-   score NUMERIC(10,4)
-   score_breakdown JSONB
-   window_start TIMESTAMPTZ
-   window_end TIMESTAMPTZ
-   calculated_at TIMESTAMPTZ
-   methodology_version VARCHAR(50)
-   UNIQUE(ranking_id, entity_type, entity_id, window_start, window_end,
    methodology_version)

### review_actions

-   id UUID PK
-   admin_user_id UUID
-   target_type VARCHAR(40)
-   target_id UUID
-   action VARCHAR(40)
-   reason TEXT NULL
-   before_data JSONB NULL
-   after_data JSONB NULL
-   created_at TIMESTAMPTZ

### admin_users

-   id UUID PK
-   email VARCHAR(255) UNIQUE
-   password_hash TEXT
-   role VARCHAR(30)
-   is_active BOOLEAN
-   last_login_at TIMESTAMPTZ NULL

## 2. 索引

-   `projects(category_key, first_seen_at DESC)`
-   `projects(content_status, last_seen_at DESC)`
-   `project_snapshots(project_id, observed_at DESC)`
-   `raw_items(source_id, fetched_at DESC)`
-   `articles(content_status, published_at DESC)`
-   `ranking_entries(ranking_id, window_end DESC, rank ASC)`
-   对项目名称、中文描述、标签建立 PostgreSQL GIN/全文搜索索引；MVP
    不必先引入 Elasticsearch。

## 3. 数据完整性规则

-   `external_id` 与来源组合唯一。
-   URL 规范化后用于去重，但保留原始 URL。
-   同一个采集时间窗口只允许一个有效快照。
-   采集到 null 不得覆盖已有有效指标。
-   指标变化为负数或异常跳变时标记待检查，不直接删除。
-   已发布日报引用的内容不能物理删除；采用归档/撤回。
-   排名必须记录窗口、算法版本、权重快照和计算时间。

## 4. JSONB 使用原则

JSONB
适合保存原始响应、来源证据、灵活的模型参数；经常筛选、排序、关联的字段必须是结构化列。不要把所有业务字段都塞进
JSONB。
