from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "ref_src",
    "fbclid",
    "gclid",
    "spm",
}


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    port = f":{parsed.port}" if parsed.port and parsed.port not in (80, 443) else ""
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False) if k.lower() not in TRACKING_PARAMS]
    path = re.sub(r"/+$", "", parsed.path) or "/"
    return urlunparse((scheme, f"{host}{port}", path, "", urlencode(sorted(query)), ""))


def content_hash(*parts: str) -> str:
    joined = "\n".join(part or "" for part in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return re.sub(r"-{2,}", "-", value) or "item"


def slug_for_repo(full_name: str) -> str:
    owner, _, name = full_name.partition("/")
    return f"{slugify(owner)}--{slugify(name)}"[:250]


CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "ai_agent",
        (
            "agent",
            "agentic",
            "mcp",
            "copilot",
            "autonomous",
            "multi-agent",
            "skills",
            "computer-use",
            "browser-use",
        ),
    ),
    (
        "llm",
        (
            "llm",
            "language model",
            "inference",
            "transformer",
            "llama",
            "qwen",
            "deepseek",
            "gpt",
            "rag",
            "embedding",
            "fine-tun",
            "quantization",
        ),
    ),
    (
        "testing",
        (
            "test",
            "testing",
            "pytest",
            "playwright",
            "selenium",
            "cypress",
            "benchmark",
            "e2e",
            "qa",
            "fuzzing",
        ),
    ),
    (
        "developer_tools",
        (
            "cli",
            "ide",
            "editor",
            "compiler",
            "sdk",
            "framework",
            "runtime",
            "linter",
            "formatter",
            "debugger",
            "terminal",
        ),
    ),
    (
        "infrastructure",
        (
            "kubernetes",
            "docker",
            "container",
            "cloud",
            "serverless",
            "database",
            "observability",
            "devops",
            "terraform",
            "gateway",
            "proxy",
        ),
    ),
    ("security", ("security", "vulnerability", "exploit", "pentest", "red-team", "cve", "malware", "auth")),
    ("product_design", ("design", "figma", "ui kit", "ux", "design system", "prototype")),
    ("documentation", ("documentation", "docs", "wiki", "knowledge base", "handbook")),
    ("research", ("paper", "research", "arxiv", "survey", "theorem")),
]

CATEGORY_LABELS: dict[str, str] = {
    "ai": "AI",
    "ai_agent": "AI Agent",
    "llm": "大模型",
    "developer_tools": "开发工具",
    "testing": "软件测试",
    "product_design": "产品设计",
    "documentation": "技术文档",
    "security": "安全",
    "infrastructure": "基础设施",
    "research": "研究论文",
}


def classify(*texts: str) -> str:
    haystack = " ".join(t or "" for t in texts).lower()
    best, best_hits = "developer_tools", 0
    for key, needles in CATEGORY_RULES:
        hits = sum(1 for needle in needles if needle in haystack)
        if hits > best_hits:
            best, best_hits = key, hits
    return best


@dataclass
class NormalizedProject:
    full_name: str
    name: str
    owner: str
    description: str
    repository_url: str
    homepage_url: str | None
    language: str | None
    topics: list[str] = field(default_factory=list)
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    license_spdx: str | None = None
    pushed_at: datetime | None = None
    archived: bool = False
    category_key: str | None = None
    external_id: str | None = None

    @property
    def slug(self) -> str:
        return slug_for_repo(self.full_name)

    @property
    def one_liner(self) -> str:
        text = re.sub(r"\s+", " ", self.description or "").strip()
        if not text:
            return "暂无来源简介"
        return text[:140] + ("…" if len(text) > 140 else "")


# ---- site topic taxonomy (competitor-aligned, keyword driven) ----

SITE_TOPICS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("ai", "AI 工具", "AI 应用、LLM、Agent、RAG 等开源项目",
     ("ai", "llm", "agent", "gpt", "claude", "rag", "embedding", "inference", "model", "prompt", "mcp")),
    ("agent-rag", "Agent/RAG", "Agent、RAG、知识库问答与 AI 工作流项目",
     ("agent", "agentic", "mcp", "rag", "skills", "copilot", "workflow", "tool-use", "memory")),
    ("developer-tools", "开发工具", "CLI、SDK、框架、调试、测试与自动化工具",
     ("cli", "sdk", "framework", "debug", "linter", "formatter", "editor", "ide", "terminal", "devtool")),
    ("mobile", "移动端", "Android、iOS、跨平台与移动开发相关项目",
     ("android", "ios", "flutter", "react-native", "swift", "kotlin", "mobile", "dart")),
    ("self-hosted", "自托管", "适合私有化部署和个人服务器运行的项目",
     ("self-hosted", "selfhosted", "docker", "homelab", "nas", "private")),
    ("data-engineering", "数据工程", "ETL、数据管道、BI、分析与可视化项目",
     ("etl", "data-pipeline", "bi", "analytics", "dataframe", "warehouse", "spark", "airflow")),
    ("frontend", "前端", "前端框架、组件、构建与 UI 工具",
     ("frontend", "react", "vue", "svelte", "css", "tailwind", "vite", "webpack", "ui")),
    ("security", "安全", "安全扫描、漏洞分析、身份认证与防护工具",
     ("security", "vulnerability", "pentest", "red-team", "cve", "malware", "auth", "exploit")),
    ("backend", "后端", "服务端框架、API、微服务与后端工具",
     ("backend", "api", "microservice", "grpc", "rest", "server", "fastapi", "django", "spring")),
    ("testing", "测试/质量", "测试框架、自动化测试、质量工程与 Mock 工具",
     ("test", "testing", "pytest", "playwright", "selenium", "cypress", "e2e", "qa", "fuzz")),
    ("ops", "运维", "监控、部署、日志、CI/CD 与 SRE 工具",
     ("devops", "kubernetes", "monitoring", "observability", "ci", "cd", "terraform", "sre", "prometheus")),
    ("database", "数据库", "数据库、缓存、数据处理相关项目",
     ("database", "sql", "postgres", "mysql", "redis", "sqlite", "vector", "orm", "cache")),
    ("docs", "文档/知识库", "文档站、知识库、笔记、协作与内容组织工具",
     ("documentation", "docs", "wiki", "knowledge", "notes", "markdown", "handbook")),
    ("design-ui", "设计/UI", "设计系统、图标、组件资产与设计协作工具",
     ("design", "design-system", "figma", "icons", "ui-kit", "prototype")),
    ("multimedia", "多媒体", "图片、音视频、直播、媒体处理与创作工具",
     ("video", "audio", "image", "ffmpeg", "media", "streaming", "codec")),
    ("system-runtime", "系统/Runtime", "操作系统、Runtime、虚拟化、编译器与底层基础设施",
     ("runtime", "compiler", "kernel", "os", "vm", "wasm", "virtualization", "rust", "zig")),
]

TOPIC_LABELS: dict[str, str] = {key: name for key, name, _desc, _kw in SITE_TOPICS}
TOPIC_DESCRIPTIONS: dict[str, str] = {key: desc for key, _name, desc, _kw in SITE_TOPICS}


# Short keywords match substrings far too easily ("ai" in "detail"); they only count in topic tags.
STRICT_KEYWORDS = {"ai", "os", "vm", "ci", "cd", "ui", "rest", "sql", "bi", "mcp", "rag", "cli", "sdk", "ide"}


def site_topics_for(topics: str, description: str = "", name: str = "") -> list[str]:
    """Map GitHub topics/description onto the site taxonomy.

    Topic tags weigh most, the name next, the description last; ambiguous short words are only
    trusted inside topic tags so a description containing "email" never becomes a mail topic.
    """
    tags = topics.lower()
    desc = description.lower()
    title = name.lower()
    scored: list[tuple[float, str]] = []
    for key, _label, _desc, keywords in SITE_TOPICS:
        score = 0.0
        for keyword in keywords:
            if keyword in STRICT_KEYWORDS:
                if keyword in tags.split():
                    score += 3
                continue
            if keyword in tags.split():
                score += 3
            elif keyword in tags:
                score += 2
            elif keyword in title:
                score += 2
            elif keyword in desc:
                score += 1
        if score:
            scored.append((score, key))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [key for _score, key in scored[:4]] or ["developer-tools"]


LANGUAGE_ZH = {
    "Python": "Python",
    "TypeScript": "TypeScript",
    "JavaScript": "JavaScript",
    "Rust": "Rust",
    "Go": "Go",
    "C": "C",
    "C++": "C++",
    "C#": "C#",
    "Java": "Java",
    "Kotlin": "Kotlin",
    "Swift": "Swift",
    "Dart": "Dart",
    "Shell": "Shell",
    "HTML": "HTML",
    "CSS": "CSS",
    "PHP": "PHP",
    "Ruby": "Ruby",
    "Lua": "Lua",
    "Zig": "Zig",
    "Vue": "Vue",
}


def chinese_description(
    *,
    name: str,
    owner: str,
    category_key: str | None,
    topics: list[str],
    language: str | None,
    license_spdx: str | None,
    stars: int | None,
    description: str | None,
) -> str:
    """Chinese summary that leads with what the project does.

    An earlier version opened with "X 是 Y 发布在 GitHub 上的开源项目", which
    repeated the header and told a reader nothing. The source description is the
    only field that states the actual function, so it leads whenever it exists;
    the remaining clauses are short, verifiable facts.
    """
    label = CATEGORY_LABELS.get(category_key or "", "开发工具")
    parts: list[str] = []
    source = (description or "").strip()
    # A Chinese reader should not get a raw English README line as the summary.
    # When the source description has no CJK characters, fall back to a short
    # Chinese statement of what the project is, plus its declared topics.
    # Judge the first clause, not the whole string: a mostly English README line
    # with one Chinese aside (e.g. "Formerly Colleague Skill（原同事 Skill）")
    # must not pass as a Chinese summary.
    first_clause = re.split(r"[。.!?！？]", source, maxsplit=1)[0] if source else ""
    cjk_chars = sum(1 for ch in first_clause if "\u4e00" <= ch <= "\u9fff")
    has_cjk = cjk_chars >= max(4, len(first_clause) * 0.15)
    topic_text = "、".join(TOPIC_LABELS[t] for t in topics[:3] if t in TOPIC_LABELS)
    if source and has_cjk:
        parts.append(source.rstrip(" .。") + "。")
    else:
        head = f"{name} 是 {owner} 开源的{label}项目"
        if topic_text:
            head += f"，面向{topic_text}"
        parts.append(head + "。")

    facts: list[str] = []
    if language:
        facts.append(f"用 {LANGUAGE_ZH.get(language, language)} 编写")
    if license_spdx and license_spdx not in {"NOASSERTION", "OTHER"}:
        facts.append(f"{license_spdx} 许可")
    if stars:
        facts.append(f"GitHub Star {stars:,}")
    if topic_text:
        facts.append(f"归在{topic_text}方向")
    if facts:
        parts.append("、".join(facts) + "。")
    return "".join(parts)
