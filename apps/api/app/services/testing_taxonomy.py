"""Category and enum vocabulary for the testing channel.

Constants, not a table: the taxonomy is editorial and changes with a deploy,
and every screen that needs the labels already imports Python or the API.
"""

from __future__ import annotations

TESTING_CATEGORIES: list[tuple[str, str, str]] = [
    ("test_case_generation", "用例生成", "从需求/接口/页面生成测试用例、测试点、边界值"),
    ("ui_automation", "UI 自动化", "Playwright/Selenium/Cypress 等 UI 自动化的 AI 增强"),
    ("api_testing", "接口测试", "接口用例生成、Mock、契约测试、流量回放"),
    ("performance", "性能测试", "压测脚本生成、结果分析、容量评估"),
    ("security", "安全测试", "漏洞扫描、模糊测试、红队、依赖风险"),
    ("test_data", "测试数据", "造数、脱敏、数据合成、环境数据管理"),
    ("defect_analysis", "缺陷分析", "日志聚类、根因定位、缺陷去重、失败归因"),
    ("llm_eval", "大模型评测", "LLM/Agent/RAG 的评测、红队、幻觉与回归"),
    ("test_management", "测试管理", "用例管理、测试计划、质量度量、报告"),
    ("observability", "可观测性", "日志、指标、链路追踪在测试/排障中的 AI 用法"),
]

CATEGORY_NAMES: dict[str, str] = {key: name for key, name, _ in TESTING_CATEGORIES}
CATEGORY_DESCRIPTIONS: dict[str, str] = {key: desc for key, _, desc in TESTING_CATEGORIES}

PRICING_MODELS = ("open_source", "free", "freemium", "paid", "enterprise", "unknown")
DEPLOYMENTS = ("saas", "self_hosted", "hybrid", "unknown")
VERDICTS = ("worth_trying", "watch", "avoid", "reference")
STATUSES = ("draft", "published", "archived")
REVIEW_STATUSES = ("draft", "published", "archived")
SUBSCRIBER_STATUSES = ("pending", "confirmed", "unsubscribed", "bounced", "deleted")
FREQUENCIES = ("weekly", "daily", "major")
INTERESTS = ("ai_testing_tools", "ai_testing_practice", "industry", "jobs")


def category_name(key: str) -> str:
    return CATEGORY_NAMES.get(key, key)


def category_count_map(rows) -> list[dict]:
    """Order counts by the canonical taxonomy, not by query result order."""
    counts = {key: 0 for key in CATEGORY_NAMES}
    for key, count in rows:
        if key in counts:
            counts[key] = int(count)
    return [
        {"key": key, "name": name, "description": CATEGORY_DESCRIPTIONS[key], "count": counts[key]}
        for key, name, _ in TESTING_CATEGORIES
    ]
