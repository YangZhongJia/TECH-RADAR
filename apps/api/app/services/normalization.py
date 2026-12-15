from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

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


CATEGORY_LABELS_EN: dict[str, str] = {
    "ai": "AI",
    "ai_agent": "AI agent",
    "llm": "large language model",
    "developer_tools": "developer tooling",
    "testing": "software testing",
    "product_design": "product design",
    "documentation": "technical documentation",
    "security": "security",
    "infrastructure": "infrastructure",
    "research": "research",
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

# English names and descriptions for the same topic keys. The tuple above is
# the canonical definition; these two maps exist so the API can answer a
# non-Chinese request without translating at runtime.
TOPIC_NAMES_EN: dict[str, str] = {
    "ai": "AI tools",
    "agent-rag": "Agent / RAG",
    "developer-tools": "Developer tools",
    "mobile": "Mobile",
    "self-hosted": "Self-hosted",
    "data-engineering": "Data engineering",
    "frontend": "Frontend",
    "security": "Security",
    "backend": "Backend",
    "testing": "Testing and QA",
    "ops": "Ops and SRE",
    "database": "Databases",
    "docs": "Docs and knowledge",
    "design-ui": "Design and UI",
    "multimedia": "Multimedia",
    "system-runtime": "System and runtime",
}

TOPIC_DESCRIPTIONS_EN: dict[str, str] = {
    "ai": "Open-source AI apps, LLMs, agents and RAG",
    "agent-rag": "Agents, RAG, knowledge-base Q&A and AI workflows",
    "developer-tools": "CLIs, SDKs, frameworks, debugging, testing and automation",
    "mobile": "Android, iOS, cross-platform and mobile development",
    "self-hosted": "Self-hostable services and private deployments",
    "data-engineering": "ETL, pipelines, BI, analytics and visualisation",
    "frontend": "UI frameworks, components, build tools and browser tooling",
    "security": "Security tooling, auditing, scanning and hardening",
    "backend": "Services, APIs, middleware and server-side frameworks",
    "testing": "Test frameworks, runners and quality tooling",
    "ops": "Monitoring, deployment, logging, CI/CD and SRE",
    "database": "Databases, caches and data storage",
    "docs": "Documentation sites, wikis, notes and content tools",
    "design-ui": "Design systems, icons, component assets and design tooling",
    "multimedia": "Image, audio, video, streaming and media processing",
    "system-runtime": "Operating systems, runtimes, virtualisation and compilers",
}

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
    db: Session | None = None,
) -> str:
    """A card summary that says what the project DOES.

    An earlier version produced "X 是 Y 开源的开发工具项目，面向A、B。用 Z 编写、
    MIT 许可、GitHub Star N"。That sentence names the owner, the language and the
    star count -- all of which the card already shows as separate fields -- and
    never says what the software is for, so a reader cannot tell react from n8n.

    The source description therefore leads verbatim: it is the only field that
    states the actual function. Metadata is dropped entirely when there is no
    description to lead with, because a bare "X is a project by Y" repeats the
    card header and tells the reader nothing.
    """
    label = CATEGORY_LABELS.get(category_key or "", "开发工具")
    source = " ".join((description or "").split())

    if source:
        # The audience reads Chinese; translate before shortening so the cut
        # happens on Chinese sentence boundaries.
        from app.services.translate import to_chinese

        source = to_chinese(db, source)
    # An empty translation means the source had no Chinese and no translator
    # answered. Fall through to the template rather than publish English.
    if source:
        body = source.rstrip(" .。")
        if len(body) > 200:
            cut = body[:200]
            # Cut on a sentence boundary so the card does not end mid-word.
            boundary = max(cut.rfind(". "), cut.rfind("。"), cut.rfind("; "))
            body = cut[: boundary + 1].rstrip() if boundary > 120 else cut.rstrip() + "…"
        # Keep the source's own terminal mark: appending a full-width 。 to an
        # English sentence reads as a typo.
        return body + "." if body and body[-1].isascii() else body + "。"

    # No source description: describe the category, never invent features.
    topic_text = "、".join(TOPIC_LABELS[t] for t in topics[:3] if t in TOPIC_LABELS)
    head = f"{name} 是一个{label}方向的 GitHub 开源项目"
    if topic_text:
        head += f"，涉及{topic_text}"
    facts: list[str] = []
    if language:
        facts.append(f"{LANGUAGE_ZH.get(language, language)} 编写")
    if license_spdx and license_spdx not in {"NOASSERTION", "OTHER"}:
        facts.append(f"{license_spdx} 许可")
    if stars:
        facts.append(f"Star {stars:,}")
    if facts:
        return f"{head}（{'，'.join(facts)}）。来源未提供功能描述。"
    return f"{head}。来源未提供功能描述。"


def sync_project_copy(project, analysis, db: Session | None = None) -> None:
    """Write both language columns from one approved analysis.

    Approval is the one place an editor's Chinese text reaches the public site.
    Writing only `_zh` there would leave the English page showing the older,
    pre-review sentence, so both columns are refreshed together.
    """
    from app.services.translate import to_english

    project.description_zh = analysis.summary
    # Both one-liner columns are String(200): a model or a translator returning a
    # paragraph used to abort the whole approve transaction on commit.
    project.one_liner_zh = (analysis.one_liner or (project.description_original or "")[:140])[:200]
    project.description_en = to_english(db, analysis.summary) or None
    project.one_liner_en = (to_english(db, project.one_liner_zh) or "")[:200] or None


def english_description(
    *,
    name: str,
    owner: str,
    category_key: str | None,
    topics: list[str],
    language: str | None,
    license_spdx: str | None,
    stars: int | None,
    description: str | None,
    db: Session | None = None,
) -> str:
    """English-only twin of :func:`chinese_description`.

    Same rule: lead with the source sentence that says what the software does,
    and fall back to a category sentence rather than inventing features.
    """
    label = CATEGORY_LABELS_EN.get(category_key or "", "open-source")
    source = " ".join((description or "").split())

    if source:
        from app.services.translate import to_english

        source = to_english(db, source)
    if source:
        body = source.rstrip(" .。")
        if len(body) > 200:
            cut = body[:200]
            boundary = max(cut.rfind(". "), cut.rfind("。"), cut.rfind("; "))
            body = cut[: boundary + 1].rstrip() if boundary > 120 else cut.rstrip() + "…"
        return body + "."

    # Topic keys are already English identifiers ("ai-agent", "developer-tools"),
    # so an English card can name them directly without a second label table.
    topic_text = ", ".join(t.replace("-", " ").replace("_", " ") for t in topics[:3])
    head = f"{name} is an open-source GitHub project in {label}"
    if topic_text:
        head += f", covering {topic_text}"
    facts: list[str] = []
    if language:
        facts.append(f"written in {language}")
    if license_spdx and license_spdx not in {"NOASSERTION", "OTHER"}:
        facts.append(f"licensed under {license_spdx}")
    if stars:
        facts.append(f"{stars:,} stars")
    if facts:
        return f"{head} ({'; '.join(facts)}). The source lists no functional description."
    return f"{head}. The source lists no functional description."


MODEL_TASK_ZH: dict[str, str] = {
    "text-generation": "文本生成",
    "image-text-to-text": "图文理解",
    "text-to-image": "文生图",
    "automatic-speech-recognition": "语音识别",
    "feature-extraction": "特征提取",
    "text-to-speech": "语音合成",
    "image-classification": "图像分类",
    "question-answering": "问答",
    "summarization": "文本摘要",
    "translation": "翻译",
    "object-detection": "目标检测",
    "audio-classification": "音频分类",
    "general": "通用任务",
}

MODEL_TASK_EN: dict[str, str] = {
    "text-generation": "text generation",
    "image-text-to-text": "image-text understanding",
    "text-to-image": "text-to-image",
    "automatic-speech-recognition": "speech recognition",
    "feature-extraction": "feature extraction",
    "text-to-speech": "text-to-speech",
    "image-classification": "image classification",
    "question-answering": "question answering",
    "summarization": "summarisation",
    "translation": "translation",
    "object-detection": "object detection",
    "audio-classification": "audio classification",
    "general": "general-purpose tasks",
}


def model_description(
    *,
    display_name: str,
    provider: str,
    category: str,
    context_window: int | None,
    downloads: int | None,
    likes: int | None,
    license_name: str | None,
    observation_score: float | None,
    language: str,
) -> str:
    """A model blurb assembled from stored fields, with no translation call.

    Every clause below is a fact already in the row: the task, the provider, the
    context window, the counts, the licence. Nothing is inferred about ability,
    so this reads the same whether an LLM is configured or not -- and it costs
    nothing to regenerate on a nightly run.
    """
    if language == "en":
        task = MODEL_TASK_EN.get(category, category.replace("-", " "))
        head = f"{display_name} by {provider} is built for {task}"
        facts: list[str] = []
        if context_window:
            facts.append(f"{context_window:,}-token context window")
        if downloads:
            facts.append(f"{downloads:,} downloads in the last 30 days")
        if likes:
            facts.append(f"{likes:,} likes")
        if license_name:
            facts.append(f"licence {license_name}")
        if observation_score is not None:
            facts.append(f"SWE-bench Verified resolved rate {float(observation_score):.1f}%")
        body = head + (" (" + "; ".join(facts) + ")" if facts else "") + "."
        return body + " These are source fields, not our own measurements, and imply no ranking."

    task = MODEL_TASK_ZH.get(category, category)
    head = f"{display_name} 由 {provider} 发布，面向{task}"
    facts_zh: list[str] = []
    if context_window:
        facts_zh.append(f"{context_window:,} token 上下文")
    if downloads:
        facts_zh.append(f"近 30 天下载 {downloads:,}")
    if likes:
        facts_zh.append(f"公开点赞 {likes:,}")
    if license_name:
        facts_zh.append(f"许可证 {license_name}")
    if observation_score is not None:
        facts_zh.append(f"SWE-bench Verified 解决率 {float(observation_score):.1f}%")
    body_zh = head + ("（" + "，".join(facts_zh) + "）" if facts_zh else "") + "。"
    return body_zh + "以上为来源字段，未做实测，不代表能力排名。"
