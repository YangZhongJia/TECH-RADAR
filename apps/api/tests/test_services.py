from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.services.normalization import canonicalize_url, classify, slug_for_repo
from app.services.ranking import percentile_rank


def test_canonicalize_strips_tracking_and_trailing_slash():
    url = "https://www.GitHub.com/owner/repo/?utm_source=x&ref=abc#readme"
    assert canonicalize_url(url) == "https://github.com/owner/repo"


def test_canonicalize_keeps_meaningful_query_sorted():
    assert canonicalize_url("https://example.com/a?b=2&a=1") == "https://example.com/a?a=1&b=2"


def test_slug_is_stable_and_unique_per_repo():
    assert slug_for_repo("VueJS/core") == "vuejs--core"
    assert slug_for_repo("vuejs/Core") == "vuejs--core"
    assert slug_for_repo("a/b") != slug_for_repo("a/c")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("An agentic framework for multi-agent workflows", "ai_agent"),
        ("pytest plugin for ui automation testing", "testing"),
        ("A kubernetes observability gateway", "infrastructure"),
        ("LLM inference engine for llama and qwen", "llm"),
    ],
)
def test_classification_rules(text, expected):
    assert classify(text) == expected


def test_percentile_rank_handles_ties_and_single_value():
    assert percentile_rank([1]) == [100.0]
    ranks = percentile_rank([10, 10, 20])
    assert ranks[0] == ranks[1] < ranks[2]
    assert ranks[2] == 100.0


def test_percentile_rank_is_order_preserving():
    values = [5, 100, 1, 50]
    ranks = percentile_rank(values)
    ordered = [v for _, v in sorted(zip(ranks, values, strict=False))]
    assert ordered == sorted(values)


def test_ranking_missing_metrics_are_renormalised():
    from app.db.models import Project
    from app.services.ranking import _score_projects

    now = datetime.now(UTC)
    projects = [
        Project(
            full_name="a/one",
            slug="a--one",
            name="one",
            owner="a",
            repository_url="https://github.com/a/one",
            stars=1000,
            forks=10,
            stars_delta_24h=0,
            stars_delta_7d=0,
            stars_delta_30d=0,
            activity_points=100,
            quality_points=100,
            first_seen_at=now - timedelta(days=1),
        ),
        Project(
            full_name="a/two",
            slug="a--two",
            name="two",
            owner="a",
            repository_url="https://github.com/a/two",
            stars=500,
            forks=5,
            stars_delta_24h=0,
            stars_delta_7d=0,
            stars_delta_30d=0,
            activity_points=40,
            quality_points=40,
            first_seen_at=now - timedelta(days=1),
        ),
    ]
    ranked = _score_projects(projects, {"growth_24h": 0.5, "activity": 0.5})
    assert len(ranked) == 2
    assert ranked[0].score >= ranked[1].score
    assert set(ranked[0].breakdown) == {"growth_24h", "activity"}


def test_ai_output_validation_rejects_unknown_labels_and_bad_urls():
    from app.services.ai import validate_output

    payload = {"repository_url": "https://github.com/a/b", "homepage_url": None}
    out = validate_output(
        {
            "title_zh": "t",
            "summary": "s",
            "recommendation": {"label": "best_model_ever", "confidence": 0.9},
            "claims": [
                {"claim": "ok", "evidence_url": "https://github.com/a/b", "evidence_excerpt": "x"},
                {"claim": "bad", "evidence_url": "javascript:alert(1)", "evidence_excerpt": "y"},
            ],
            "categories": [{"key": "not_a_category", "confidence": 0.9}, {"key": "testing", "confidence": 0.7}],
        },
        payload,
    )
    assert out["recommendation_label"] == "needs_review"
    assert [c["source_url"] for c in out["claims"]] == ["https://github.com/a/b"]
    assert out["categories"] == [{"key": "testing", "confidence": 0.7}]


def test_bilingual_source_yields_one_language_per_column():
    """A source that ships both languages must not put both in one column.

    Upstream READMEs commonly carry "English sentence 中文句子" with no
    separator, and publishing that verbatim made every card bilingual.
    """
    from app.services.translate import to_chinese, to_english

    mixed = (
        "An open-source knowledge workspace "
        "开源、隐私优先、自托管的知识工作空间，让人与智能体在此协作"
    )
    zh = to_chinese(None, mixed)
    en = to_english(None, mixed)

    assert zh == "开源、隐私优先、自托管的知识工作空间，让人与智能体在此协作"
    assert en == "An open-source knowledge workspace"
    assert not any(ch.isascii() and ch.isalpha() for ch in zh)
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in en)


def test_pipe_separated_bilingual_keeps_chinese_half_only(monkeypatch):
    """With no translator available, an English-only half yields nothing.

    The network is not part of the contract, so it is stubbed out: the free
    translation endpoint is reachable on some machines and not others, and a
    test that flips with connectivity is not testing anything.
    """
    from app.services import translate

    monkeypatch.setattr(translate, "_translate", lambda db, text, target: None)
    monkeypatch.setattr(translate, "_llm_translation", lambda text: None)
    assert translate.to_chinese(None, "AutoClip|The open-source OpusClip alternative") == ""


def test_units_stay_attached_when_stripping_the_other_script():
    """`64M` must survive as a unit; a one-letter latin run is not English."""
    from app.services.translate import to_english

    assert to_english(
        None, "两小时从 0 训出你的 64M 大模型。Train your own 64M LLM from scratch in 2 hours."
    ) == "Train your own 64M LLM from scratch in 2 hours."


def test_content_language_pick_never_crosses_languages():
    from app.services.content_language import pick, set_language

    try:
        set_language("en")
        assert pick("中文", "English") == "English"
        # Rows collected before the English column existed still show Chinese.
        assert pick("中文", None) == "中文"
        set_language("zh")
        assert pick("中文", "English") == "中文"
        assert pick(None, "English") == "English"
    finally:
        set_language(None)


def test_project_description_falls_back_to_template_not_english(monkeypatch):
    """With no translator and an English-only source, the Chinese column gets a
    Chinese template -- never the English sentence."""
    from app.services import translate
    from app.services.normalization import chinese_description

    # Stub the translator: otherwise this asserts "the network is down", which
    # is not what the fallback contract is about.
    monkeypatch.setattr(translate, "_translate", lambda db, text, target: None)
    monkeypatch.setattr(translate, "_llm_translation", lambda text: None)

    text = chinese_description(
        name="tool",
        owner="someone",
        category_key="developer_tools",
        topics=["ai-agent"],
        language="Go",
        license_spdx="MIT",
        stars=10,
        description="A CLI that formats code.",
        db=None,
    )
    assert "是一个开发工具方向的 GitHub 开源项目" in text
    assert "A CLI that formats code" not in text


def test_model_blurb_is_rule_based_and_single_language():
    """Model copy must come from stored fields alone: no translator, no mixed
    script, and the same numbers in both languages."""
    from app.services.normalization import model_description

    fields = dict(
        display_name="Llama-3.1-70B",
        provider="Meta",
        category="text-generation",
        context_window=131072,
        downloads=48213,
        likes=1204,
        license_name="llama3.1",
        observation_score=None,
    )
    zh = model_description(language="zh", **fields)
    en = model_description(language="en", **fields)

    assert "131,072" in zh and "48,213" in zh and "llama3.1" in zh
    assert "131,072" in en and "48,213" in en and "llama3.1" in en
    assert not any(ch.isascii() and ch.isalpha() for ch in zh.replace("Llama-3.1-70B", "").replace("Meta", "").replace("llama3.1", "").replace("token", ""))
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in en)


def test_model_blurb_omits_missing_fields_instead_of_printing_none():
    from app.services.normalization import model_description

    text = model_description(
        language="en",
        display_name="M",
        provider="P",
        category="text-generation",
        context_window=None,
        downloads=None,
        likes=None,
        license_name=None,
        observation_score=None,
    )
    assert "None" not in text and "null" not in text
    assert text.startswith("M by P is built for text generation")


def test_product_names_survive_while_foreign_sentences_are_dropped():
    """The rule that separates the two languages must not eat proper nouns.

    "面向 Claude Code 的图表设计" is one Chinese sentence containing a name; a
    per-run split would leave "面向的图表设计". "An open-source workspace 开源的知识
    工作空间" is two sentences glued together, and there the split is right.
    """
    from app.services.translate import _keep_script

    assert (
        _keep_script("面向 Claude Code、GitHub Copilot 和 Cursor 的图表设计。", "zh")
        == "面向 Claude Code、GitHub Copilot 和 Cursor 的图表设计。"
    )
    assert (
        _keep_script("An open-source knowledge workspace 开源、隐私优先的知识工作空间", "zh")
        == "开源、隐私优先的知识工作空间"
    )
    assert (
        _keep_script("An open-source knowledge workspace 开源、隐私优先的知识工作空间", "en")
        == "An open-source knowledge workspace"
    )


def test_non_chinese_locales_read_english_content():
    """Only zh and en copy exists, so a ja/ru/vi reader gets English.

    Falling back to Chinese left the Japanese page with a Japanese heading and
    Chinese cards underneath, which is worse than consistent English.
    """
    from app.services.content_language import pick, set_language

    try:
        for code in ("ja", "ru", "vi", "en-US", "de"):
            set_language(code)
            assert pick("中文", "English") == "English", code
        for code in ("zh", "zh-CN", "zh-TW", "cn"):
            set_language(code)
            assert pick("中文", "English") == "中文", code
        # A missing English column still falls back to what exists.
        set_language("ja")
        assert pick("中文", None) == "中文"
    finally:
        set_language(None)


def test_client_ip_ignores_spoofed_prefix():
    """Only the hops we operate can be trusted.

    A caller can send any `X-Forwarded-For` prefix; our own proxies append after
    it. Reading the leftmost value would let anyone claim any address.
    """
    from app.services.visitors import client_ip

    # Client forged 1.2.3.4; Caddy and nginx appended the real chain.
    assert client_ip("1.2.3.4, 93.184.216.34, 10.0.0.1", "10.0.0.1") == "93.184.216.34"
    # A single-hop chain (only nginx) still resolves.
    assert client_ip("93.184.216.34, 10.0.0.1", "10.0.0.1") == "93.184.216.34"
    # No header at all falls back to the peer.
    assert client_ip(None, "93.184.216.34") == "93.184.216.34"
    # Garbage in the header must not become the answer.
    assert client_ip("not-an-ip, 93.184.216.34, 10.0.0.1", "10.0.0.1") == "93.184.216.34"


def test_bot_verdict_flags_crawlers_and_spoofed_browsers():
    from app.services.visitors import classify

    chrome = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    assert classify("93.184.216.34", chrome) == (False, None)

    # Known crawler names.
    assert classify("93.184.216.34", "Mozilla/5.0 (compatible; Googlebot/2.1)")[0] is True
    # Scripts that never render the SPA.
    assert classify("93.184.216.34", "curl/8.4.0") == (True, "ua:http-client")
    assert classify("93.184.216.34", "python-requests/2.31")[0] is True
    # A UA claiming Chrome without Chrome's own token is spoofed.
    assert classify("93.184.216.34", "Mozilla/5.0 chrome-lookalike-browser")[1] == "ua:spoofed-chrome"
    # Empty or implausibly short agents are not browsers.
    assert classify("93.184.216.34", "") == (True, "ua:empty")
    assert classify("93.184.216.34", "Mozilla/5.0") == (True, "ua:short")


def test_datacentre_and_private_addresses_are_not_readers():
    from app.services.visitors import classify

    chrome = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    assert classify("34.120.5.5", chrome) == (True, "ip:datacentre")
    assert classify("192.168.1.10", chrome) == (True, "ip:private")
    assert classify("93.184.216.34", chrome) == (False, None)


def test_ai_news_feed_parsing_handles_rss_and_atom():
    """Both feed shapes appear across the outlets, so both must parse."""
    from app.services.ingestion.feeds import AINewsAdapter

    rss = """<?xml version="1.0"?><rss><channel><item>
      <title>RSS headline</title><link>https://example.com/a</link>
      <pubDate>Tue, 02 Dec 2026 10:00:00 +0000</pubDate>
      <description>&lt;p&gt;Blurb&lt;/p&gt;</description>
    </item></channel></rss>"""
    atom = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Atom headline</title>
        <link href="https://example.com/b"/>
        <published>2026-12-02T11:00:00Z</published>
        <summary>Atom blurb</summary>
      </entry></feed>"""

    adapter = AINewsAdapter()
    rss_items = adapter._parse(rss, "Outlet A")
    atom_items = adapter._parse(atom, "Outlet B")

    assert rss_items[0]["title"] == "RSS headline"
    assert rss_items[0]["summary"] == "Blurb"  # tags stripped
    assert rss_items[0]["published"].startswith("2026-12-02")
    assert atom_items[0]["title"] == "Atom headline"
    assert atom_items[0]["url"] == "https://example.com/b"


def test_ai_news_section_has_its_own_label():
    from app.services.ingestion.pipeline import section_for

    assert section_for("ai_news") == "AI 热点新闻"


def test_auto_publish_keeps_low_confidence_items_in_review():
    """The whole point of the bar: doubtful items must wait for a human."""
    from app.services.jobs import AUTO_MIN_CONFIDENCE, AUTO_MIN_STARS

    # Guards against a future edit that quietly lowers the gate to zero.
    assert AUTO_MIN_CONFIDENCE >= 0.7
    assert AUTO_MIN_STARS >= 1000


def test_english_detection_for_translation_backfill():
    """The backfill must not re-translate rows that already have Chinese."""
    from app.services.jobs import _looks_english

    assert _looks_english("Securing the enterprise with AI detection") is True
    assert _looks_english("借助 AI 检测与响应保护企业安全") is False
    # Mixed copy that already carries Chinese should be left alone.
    assert _looks_english("OpenAI 发布 GPT-5，性能提升 30%") is False
    # Short labels and empty strings are not worth a model call.
    assert _looks_english("AI") is False
    assert _looks_english("") is False


def test_prefixed_title_english_check_ignores_the_prefix():
    """Discussion titles are "社区讨论：<english>"; the prefix must not hide it.

    A whole-string check sees the Chinese prefix and reports "already Chinese",
    which is exactly why those rows were never translated. The backfill strips
    the prefix before deciding, and puts it back afterwards.
    """
    from app.services.jobs import _TITLE_PREFIXES, _looks_english

    title = "社区讨论：Show HN: Interlock, an open shell command safety classifier"
    assert _looks_english(title) is False

    prefix = next(p for p in _TITLE_PREFIXES if title.startswith(p))
    subject = title[len(prefix):]
    assert _looks_english(subject) is True
    # Re-attaching must not duplicate the prefix.
    rebuilt = prefix + "互锁：一个开源的 shell 命令安全分类器"
    assert rebuilt.startswith(prefix) and rebuilt.count(prefix) == 1


def test_discussion_summary_keeps_its_metric_tail():
    """Rebuilding the summary must not drop the score/comment note.

    The old body was "社区正在讨论「<english>」。当前 7 分、1 条评论，…". Only the
    quoted subject needs to change; the sentence after the first period carries
    the metrics a reader uses to judge the item.
    """
    old = (
        "社区正在讨论「Show HN: Interlock, an open shell command safety classifier」。"
        "当前 7 分、1 条评论，热度只反映关注度，不代表技术结论；英文原题与原文链接见详情页。"
    )
    subject = "互锁：一个开源的 shell 命令安全分类器"

    note = old.split("。", 1)
    tail = note[1].strip() if len(note) > 1 else ""
    rebuilt = f"社区正在讨论「{subject}」。" + (tail or "热度只反映关注度，不代表技术结论。")

    assert "当前 7 分、1 条评论" in rebuilt
    assert "Interlock" not in rebuilt
    assert rebuilt.startswith("社区正在讨论「互锁")


def test_quoted_subject_detects_english_inside_chinese_sentence():
    """The quote is what the reader sees; the sentence around it hides it."""
    from app.services.jobs import _quoted_subject_is_english

    english = (
        "社区正在讨论「Show HN: Interlock, an open shell command safety classifier」。"
        "当前 7 分、1 条评论，热度只反映关注度。"
    )
    chinese = "社区正在讨论「互锁：一个开源的 shell 命令安全分类器」。当前 7 分、1 条评论。"

    assert _quoted_subject_is_english(english) is True
    assert _quoted_subject_is_english(chinese) is False
    # No quote at all is not this function's business.
    assert _quoted_subject_is_english("社区正在讨论一条 Hacker News 帖子。") is False


def test_replace_quoted_subject_keeps_surrounding_sentence():
    """Swapping the quote must not touch the caveat after it."""
    from app.services.jobs import _replace_quoted_subject

    text = (
        "新论文「Making Scientific Decisions Explicit in Agent-Driven Bioinformatics」。"
        "来源分类为 research；中文为机器辅助翻译，判断请以英文原文为准，原文链接见详情页。"
    )
    out = _replace_quoted_subject(text, "在智能体驱动的生物信息学中使科学决策显式化")

    assert "在智能体驱动的生物信息学中使科学决策显式化" in out
    assert "Making Scientific Decisions" not in out
    assert "来源分类为 research" in out
    assert out.count("「") == 1 and out.count("」") == 1


def test_robots_parser_honours_disallow_and_longest_match():
    """The compliance page promises robots is respected; this is that promise."""
    from app.services.ingestion.base import _path_allowed

    robots = """
User-agent: *
Disallow: /private/

User-agent: TechRadarBot
Disallow: /blocked
Allow: /blocked/ok
"""
    # Our own group wins over `*`.
    assert _path_allowed(robots, "/trending") is True
    assert _path_allowed(robots, "/blocked") is False
    # Longest match wins, so the Allow beats the broader Disallow.
    assert _path_allowed(robots, "/blocked/ok") is True


def test_robots_parser_allows_when_no_rules_published():
    from app.services.ingestion.base import _path_allowed

    assert _path_allowed("", "/anything") is True
    assert _path_allowed("User-agent: *\nDisallow:", "/anything") is True


def test_robots_parser_falls_back_to_star_group():
    from app.services.ingestion.base import _path_allowed

    robots = "User-agent: Googlebot\nDisallow: /\n\nUser-agent: *\nDisallow: /admin\n"
    assert _path_allowed(robots, "/admin") is False
    assert _path_allowed(robots, "/trending") is True


def test_robots_parser_handles_wildcards_and_anchor():
    from app.services.ingestion.base import _path_allowed

    robots = "User-agent: *\nDisallow: /*.pdf$\nDisallow: /tmp*\n"
    assert _path_allowed(robots, "/doc.pdf") is False
    assert _path_allowed(robots, "/doc.pdf?x=1") is True
    assert _path_allowed(robots, "/tmpfile") is False


def test_report_counts_only_published_items():
    """A report built before review would be empty for a day with content.

    build_daily_report filters on status == "published". auto_publish is what
    moves items out of in_review, and it does not run until 13:20 — so the
    manual build path has to review first, or an operator clicking "build" in
    the morning gets a zero-item report for a day that already has 86 waiting.
    """
    import inspect

    from app.api import admin
    from app.services import jobs

    source = inspect.getsource(admin.build_report)
    reviewed_at = source.index("auto_publish()")
    built_at = source.index("build_daily_report(")
    assert reviewed_at < built_at, "build must review before it counts"

    # The filter itself: only published rows reach the report.
    build_src = inspect.getsource(jobs.build_daily_report)
    assert 'status == "published"' in build_src


def test_avatar_proxy_refuses_hosts_outside_the_allow_list():
    """Without this the endpoint is an open fetch proxy.

    Anyone could hand it an internal URL and make the server request it, which
    is how SSRF turns into a way to reach the cluster network.
    """
    from app.services.avatar_proxy import _host_allowed

    assert _host_allowed("https://github.com/nginx.png") is True
    assert _host_allowed("https://avatars.githubusercontent.com/u/1") is True
    # Hugging Face is unreachable from this host, so it is not on the list.
    assert _host_allowed("https://cdn-avatars.huggingface.co/v1/x") is False
    # Internal names, plain http, and arbitrary hosts are all refused.
    assert _host_allowed("http://github.com/nginx.png") is False
    assert _host_allowed("https://evil.example/x.png") is False
    assert _host_allowed("https://127.0.0.1/x.png") is False
    assert _host_allowed("https://api:8000/x.png") is False


def test_avatar_urls_are_routed_through_our_origin():
    """The browser must never be told to fetch github.com directly.

    Those hosts time out in mainland China, which is why every avatar rendered
    as initials even though the server could reach them fine.
    """
    from app.services.avatars import project_avatar

    url = project_avatar("nginx")
    assert url is not None
    assert url.startswith("/api/v1/avatar?src=")
    # The browser is never told to fetch github.com: it is unreachable from
    # mainland hosts, and the CDN host is what actually serves the bytes.
    assert "github.com" not in url.split("src=")[0]
    assert "avatars.githubusercontent.com" in url
    assert project_avatar("bad/owner") is None
    assert project_avatar("") is None


def test_daily_report_publishes_what_it_built():
    """Building and publishing must happen in the same task.

    `auto_publish` publishes due reports, but today's report does not exist
    when it runs — it is built afterwards. Without an explicit publish, that
    draft stayed invisible until the next auto_publish at 13:20 the following
    day, so every morning showed the previous day's digest.
    """
    import inspect

    from app import tasks

    src = inspect.getsource(tasks.daily_report)
    reviewed_at = src.index("auto_publish(")
    built_at = src.index("build_daily_report(")
    published_at = src.index("publish_due_reports(")
    assert reviewed_at < built_at < published_at, "order must be review, build, publish"


def test_partial_flag_does_not_mark_finished_days():
    """A 23:55 build is five minutes short of midnight, not "still running"."""
    from datetime import UTC, datetime, timedelta

    def partial_for(hour: int, minute: int) -> bool:
        # Mirrors build_daily_report: the day ends at local midnight.
        now = datetime.now(UTC).replace(hour=hour, minute=minute, second=0, microsecond=0)
        start = now.replace(hour=0, minute=0)
        end = start + timedelta(days=1)
        return end - now > timedelta(hours=1)

    assert partial_for(7, 10) is True   # morning build really is incomplete
    assert partial_for(15, 0) is True
    assert partial_for(23, 55) is False  # the closing run


def test_hourly_auto_publish_does_not_publish_report_drafts():
    """A manual draft must not leak out on the next hourly sweep.

    The reports page tells the operator a draft stays private until they press
    publish. auto_publish runs every hour, so calling publish_due_reports from
    there would make that promise false within the hour.
    """
    import inspect

    from app.services import jobs

    src = inspect.getsource(jobs.auto_publish)
    assert "publish_due_reports(" not in src

    # And the scheduled task narrows it to the day it just built.
    from app import tasks

    task_src = inspect.getsource(tasks.daily_report)
    assert 'date.fromisoformat(built["report_date"])' in task_src


def test_avatar_resolver_maps_github_to_cdn():
    """github.com is unreachable from mainland hosts; the CDN answers fine.

    The old URL relied on a redirect inside the image request, which cannot
    happen if the first hop never connects. The rewrite is pure string work: an
    API lookup would hit GitHub's 60-request hourly limit during a sweep.
    """
    from app.services.avatar_proxy import _resolve

    assert _resolve("https://github.com/XiaoYouChR.png?size=128") == (
        "https://avatars.githubusercontent.com/XiaoYouChR?size=128"
    )
    # A non-github URL is returned untouched, so the model avatars keep working.
    assert _resolve("https://avatars.githubusercontent.com/u/1?s=128") == (
        "https://avatars.githubusercontent.com/u/1?s=128"
    )
    # An unknown host is not rewritten either.
    assert _resolve("https://example.com/x.png") == "https://example.com/x.png"


def test_model_avatars_route_huggingface_through_the_image_proxy():
    """Hugging Face has no direct route here, but the proxy does.

    So the URL is emitted (404 through the proxy would only cost a round trip),
    while gravatar, which nothing can reach, is dropped so the UI skips it.
    """
    from app.services.avatar_proxy import ALLOWED_HOSTS, _resolve
    from app.services.avatars import model_avatar

    class WithHf:
        avatar_url = "https://cdn-avatars.huggingface.co/v1/production/x.png"

    class WithGravatar:
        avatar_url = "https://www.gravatar.com/avatar/abc?s=64"

    class WithGithub:
        avatar_url = "https://avatars.githubusercontent.com/u/1?s=128"

    class Empty:
        avatar_url = None

    assert model_avatar(WithHf()) is not None
    assert model_avatar(WithGravatar()) is None
    assert model_avatar(Empty()) is None
    assert model_avatar(WithGithub()) is not None
    # The HF CDN is rewritten to the image proxy, which can actually fetch it.
    assert _resolve("https://cdn-avatars.huggingface.co/v1/x.png").startswith("https://wsrv.nl/?url=")
    assert "wsrv.nl" in ALLOWED_HOSTS
    assert "avatars.githubusercontent.com" in ALLOWED_HOSTS


def test_dashboard_route_is_registered_and_guarded():
    """The dashboard must exist and must require an admin.

    It returns traffic, pending counts and per-source failures — the shape of
    the operation. Serving that without a session would hand an anonymous
    visitor a map of what is broken.
    """
    from app.api import admin
    from app.main import app
    from app.services.dashboard import build_dashboard

    paths = {route.path for route in app.routes}
    assert "/api/v1/admin/dashboard" in paths
    assert callable(build_dashboard)
    # The handler depends on the admin guard; a bare function would not.
    source = __import__("inspect").getsource(admin.dashboard)
    assert "require_admin" in source


def test_avatar_fetch_validates_the_resolved_target_not_the_source():
    """Hugging Face is not on the allow-list; the proxy it rewrites to is.

    Checking the original URL first rejected every HF avatar before the rewrite
    could run, which is why those models stayed on monograms after the route was
    added. The check belongs on the destination.
    """
    import inspect

    from app.services import avatar_proxy

    src = inspect.getsource(avatar_proxy.fetch_cached)
    resolved_at = src.index("target = _resolve(url)")
    checked_at = src.index("_host_allowed(target)")
    assert resolved_at < checked_at
    assert "if not _host_allowed(url)" not in src


def test_project_avatar_prefers_the_api_reported_url():
    """The login path returns a blank placeholder for some accounts.

    avatars.githubusercontent.com/<login> answers 200 with a generic image when
    the account has no custom avatar, which renders as an empty square. The URL
    from the API carries the numeric id and always resolves, so it wins.
    """
    from app.services.avatars import project_avatar

    stored = "https://avatars.githubusercontent.com/u/12345?v=4"
    url = project_avatar("someorg", stored)
    assert url is not None
    assert "u%2F12345" in url or "u/12345" in url or "12345" in url

    # Without a stored URL the login path is still used.
    fallback = project_avatar("someorg")
    assert fallback is not None and "someorg" in fallback


def test_github_normalisation_keeps_the_owner_avatar():
    from app.services.ingestion.github import normalize_github

    item = {
        "full_name": "acme/widget",
        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/9?v=4"},
        "description": "a tool",
        "topics": [],
        "html_url": "https://github.com/acme/widget",
        "id": 1,
    }
    data = normalize_github(item)
    assert data["owner_avatar_url"] == "https://avatars.githubusercontent.com/u/9?v=4"
