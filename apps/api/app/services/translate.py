"""Chinese rendering of English project descriptions.

TECH RADAR is a Chinese-language site, but almost every upstream description is
English. Showing the English sentence was better than showing a metadata
template, but still not readable for the audience. This module translates the
description to Chinese and caches the result, so a repeated collection run does
not pay for the same sentence twice.

Everything here degrades to the original text: a translation outage must never
drop a project or blank its summary.
"""

from __future__ import annotations

import hashlib
import logging
import re

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

logger = logging.getLogger("techradar.translate")

TRANSLATE_URL = "https://api.mymemory.translated.net/get"
# Free tier caps a single request; longer descriptions are cut before sending.
MAX_CHARS = 480
TIMEOUT = 8.0


def _cache_key(text: str, target: str = "zh") -> str:
    """Hash of source text plus direction, so zh and en entries never collide.

    The zh key keeps its original shape: rows written before this change are
    still valid Chinese translations and re-translating them would cost quota
    for nothing.
    """
    payload = text if target == "zh" else f"{target}\x00{text}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _cached(db: Session, text: str, target: str = "zh") -> str | None:
    from app.db.models import TranslationCache

    row = db.execute(
        select(TranslationCache).where(TranslationCache.source_hash == _cache_key(text, target))
    ).scalar_one_or_none()
    return row.target_text if row else None


def _store(
    db: Session, text: str, translated: str, provider: str = "llm", target: str = "zh"
) -> None:
    from app.db.models import TranslationCache

    db.add(
        TranslationCache(
            source_hash=_cache_key(text, target),
            source_text=text[:1000],
            target_text=translated[:1000],
            provider=provider,
        )
    )


def _llm_translation(text: str) -> str | None:
    """Translate via the configured LLM, which reads technical English better
    than the free endpoint and has no daily quota."""
    from app.services.ai import llm_available
    from app.services.llm_budget import can_spend, llm_headers, record_spend

    if not llm_available() or not can_spend():
        return None
    from app.core.config import settings

    body = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是技术站点编辑。把给定的英文项目简介翻译成简体中文，只输出译文。"
                    "保留产品名、库名、命令与版本号原文。不要添加解释、不要加引号、不要翻译代码。"
                    "如果原文已经是中文，原样返回。\n"
                    "术语必须按以下对应翻译，不得意译成日常词义：\n"
                    "agent / agentic → 智能体；agents → 智能体；"
                    "MCP server → MCP 服务器；skill / skills → 技能；"
                    "framework → 框架；workflow → 工作流；prompt → 提示词；"
                    "embedding → 向量嵌入；fine-tuning → 微调；"
                    "benchmark → 基准测试；inference → 推理；"
                    "self-hosted → 自托管；open-source → 开源；"
                    "token → token（不翻译）；context window → 上下文窗口。"
                ),
            },
            {"role": "user", "content": text[:MAX_CHARS]},
        ],
    }
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers=llm_headers(),
            json=body,
            timeout=30.0,
        )
        response.raise_for_status()
        data = response.json()
        translated = (data["choices"][0]["message"]["content"] or "").strip()
        usage = data.get("usage") or {}
        record_spend(
            settings.llm_model,
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )
    except Exception as exc:  # noqa: BLE001 - translation is best-effort
        logger.debug("llm translation failed: %s", type(exc).__name__)
        return None
    if not translated or not _has_cjk(translated):
        return None
    return translated


def _llm_translation_en(text: str) -> str | None:
    """Translate Chinese copy into English.

    Only agent/model blurbs written by this site need this direction; upstream
    project descriptions are already English and never take this path.
    """
    from app.services.ai import llm_available
    from app.services.llm_budget import can_spend, llm_headers, record_spend

    if not llm_available() or not can_spend():
        return None
    from app.core.config import settings

    body = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You translate Chinese technical copy into natural English. "
                    "Output the translation only: no notes, no quotes, no preamble. "
                    "Keep product names, library names, commands, version numbers and "
                    "licence identifiers unchanged. If the input is already English, "
                    "return it unchanged. Translate these terms consistently: "
                    "智能体 -> agent, 技能 -> skill, 框架 -> framework, "
                    "工作流 -> workflow, 提示词 -> prompt, 微调 -> fine-tuning, "
                    "基准测试 -> benchmark, 推理 -> inference, 自托管 -> self-hosted, "
                    "开源 -> open source, 上下文窗口 -> context window."
                ),
            },
            {"role": "user", "content": text[:MAX_CHARS]},
        ],
    }
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers=llm_headers(),
            json=body,
            timeout=30.0,
        )
        response.raise_for_status()
        data = response.json()
        translated = (data["choices"][0]["message"]["content"] or "").strip()
        usage = data.get("usage") or {}
        record_spend(
            settings.llm_model,
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )
    except Exception as exc:  # noqa: BLE001 - translation is best-effort
        logger.debug("llm english translation failed: %s", type(exc).__name__)
        return None
    # A Chinese echo means the model ignored the instruction; publishing it as
    # English would defeat the point of the column.
    if not translated or _has_cjk(translated):
        return None
    return translated


def _request_translation(text: str) -> str | None:
    """One HTTP call, no retries. Returns None on any failure."""
    try:
        response = httpx.get(
            TRANSLATE_URL,
            params={"q": text[:MAX_CHARS], "langpair": "en|zh-CN"},
            timeout=TIMEOUT,
        )
        if response.status_code != 200:
            return None
        payload = response.json()
    except Exception as exc:  # noqa: BLE001 - translation is best-effort
        logger.debug("translation request failed: %s", type(exc).__name__)
        return None

    if payload.get("responseStatus") != 200:
        return None
    translated = (payload.get("responseData") or {}).get("translatedText") or ""
    translated = translated.strip()
    # The free API echoes the query back when it has no translation; that would
    # pass English off as Chinese.
    if not translated or translated.lower() == text[:MAX_CHARS].strip().lower():
        return None
    if not any("\u4e00" <= ch <= "\u9fff" for ch in translated):
        return None
    return translated


_CJK = "\u4e00\u9fff"


def _has_cjk(text: str) -> bool:
    return any(_CJK[0] <= ch <= _CJK[1] for ch in text)


def _latin_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for ch in letters if ch.isascii()) / len(letters)


def _split_bilingual(text: str) -> tuple[str, str] | None:
    """Split "中文 | English" into its two halves.

    The separator is also used as a brand prefix ("AutoClip｜The open-source
    OpusClip alternative"), so a short first part is a name, not the English
    half. Taking the longest part of each script keeps the sentence and drops
    the name, which the card already shows as the project title.
    """
    for sep in ("|", "\uff5c"):
        if sep not in text:
            continue
        parts = [p.strip() for p in text.split(sep) if p.strip()]
        if len(parts) < 2:
            continue
        # A part is "the Chinese half" only if it is predominantly Chinese;
        # the long half often glues an English sentence to a Chinese one, and
        # the script runs inside it are split later.
        chinese = [p for p in parts if _has_cjk(p)]
        latin = [p for p in parts if not _has_cjk(p)]
        if chinese and latin:
            return max(chinese, key=len), max(latin, key=len)
    return None


# Short enough that a brand name ("OpenAI") never counts as an English half,
# long enough that a real sentence does.
_MIN_BILINGUAL_HALF = 12

_SENTENCE_END = re.compile(r"(?<=[。！？.!?;；])\s*")


def _script_runs(text: str) -> list[tuple[str, str]]:
    """Split a string into runs of one script: cjk, latin, or neutral.

    Handles the punctuation-free case ("English sentence 中文句子") that a
    sentence splitter cannot see, because the two halves share no separator.
    A single latin letter is neutral: in "64M 大模型" the M belongs to the
    number, and treating it as English cut the sentence in half.
    """
    runs: list[tuple[str, str]] = []
    current = ""
    kind = "neutral"
    for ch in text:
        if _has_cjk(ch):
            this = "cjk"
        elif ch.isascii() and ch.isalpha():
            this = "latin"
        else:
            this = kind
        if this != kind and current:
            runs.append((kind, current))
            current = ""
        kind = this
        current += ch
    if current:
        runs.append((kind, current))
    # Demote one-letter latin runs to neutral and merge neighbours, so digits
    # and their unit ("64M") stay in one piece.
    merged: list[tuple[str, str]] = []
    for kind, chunk in runs:
        if kind == "latin" and len(chunk.strip()) == 1:
            kind = "neutral"
        if merged and merged[-1][0] == kind:
            merged[-1] = (kind, merged[-1][1] + chunk)
        else:
            merged.append((kind, chunk))
    return merged


def _keep_script(text: str, target: str) -> str | None:
    """Keep the parts written in `target`'s script.

    The distinction that matters is *where* the other script sits:

    * Surrounded by the target script -- "面向 Claude Code 的图表设计" -- it is
      a product name inside a sentence, so the sentence is kept verbatim.
    * At an edge of the sentence, with the target script only on one side --
      "An open-source workspace 开源的知识工作空间" -- it is a separate
      sentence that lost its full stop, so the runs are split.

    A sentence with none of the target script is dropped outright, which is how
    a pure English restatement leaves Chinese copy and vice versa.
    """
    want_cjk = target == "zh"
    want = "cjk" if want_cjk else "latin"
    kept: list[str] = []
    for sentence in (p for p in _SENTENCE_END.split(text) if p.strip()):
        runs = _script_runs(sentence)
        if not any(kind == want for kind, _chunk in runs):
            continue
        # Is every run of the other script enclosed by target-script runs?
        foreign = "latin" if want_cjk else "cjk"
        enclosed = all(
            i > 0
            and i + 1 < len(runs)
            and runs[i - 1][0] == want
            and runs[i + 1][0] == want
            for i, (kind, _chunk) in enumerate(runs)
            if kind == foreign
        )
        if enclosed:
            kept.append(sentence.strip())
            continue
        for kind, chunk in runs:
            fragment = chunk.strip()
            # A fragment shorter than a phrase is the tail of a sentence that
            # was mostly in the other language ("… 的 AI 视频剪辑" -> "AI").
            if kind == want and len(fragment) >= 12:
                kept.append(fragment)
    if not kept:
        return None
    joined = " ".join(kept) if not want_cjk else "".join(kept)
    return " ".join(joined.split()) if not want_cjk else joined.strip() or None


def to_chinese(db: Session | None, text: str) -> str:
    """Chinese-only rendering of `text`, or "" when only English survives.

    A bilingual page is worse than a translated one: "中文 | English original"
    makes the reader parse two languages to get one fact. So when the source
    ships both halves, keep the Chinese half; when it ships English only,
    translate it. If nothing Chinese can be produced, return "" and let the
    caller write its own Chinese template -- an empty string is honest, English
    in the Chinese column is not.
    """
    text = " ".join(text.split())
    if not text:
        return ""

    halves = _split_bilingual(text)
    if halves:
        chinese, _english = halves
        if _has_cjk(chinese) and _latin_ratio(chinese) < 0.2:
            return chinese
        text = chinese

    if _has_cjk(text):
        if _latin_ratio(text) <= 0.2:
            return text
        # One line, both languages: the Chinese run is already the sentence.
        # Translating it anyway paraphrased the source ("开源、隐私优先…" came
        # back as "开源的知识工作空间") and cost tokens for the privilege.
        kept = _keep_script(text, "zh") or ""
        if len(kept.strip()) >= _MIN_BILINGUAL_HALF:
            return kept.strip()
        translated = _llm_translation(text)
        if translated and _has_cjk(translated):
            return translated
        return _keep_script(text, "zh") or ""

    translated = _translate(db, text, "zh")
    if translated and _has_cjk(translated):
        return translated
    return _keep_script(text, "zh") or ""


def to_english(db: Session | None, text: str) -> str:
    """English-only rendering of `text`, mirroring :func:`to_chinese`."""
    text = " ".join(text.split())
    if not text:
        return ""

    halves = _split_bilingual(text)
    if halves:
        _chinese_half, latin_half = halves
        # The Latin half is already the English sentence; sending it back
        # through a model only paraphrases what the source actually said.
        if latin_half and not _has_cjk(latin_half):
            return latin_half

    if not _has_cjk(text):
        return text

    latin = _keep_script(text, "en") or ""
    if len(latin.strip()) >= _MIN_BILINGUAL_HALF:
        return latin.strip()

    translated = _translate(db, text, "en")
    if translated and not _has_cjk(translated):
        return translated
    return latin or ""


def _translate(db: Session | None, text: str, target: str) -> str | None:
    """Translate `text` into `target` ("zh" or "en"), caching the result.

    Returns None when no translator answers, so the caller decides whether a
    template or a script-stripped fragment is the right fallback.
    """
    if db is not None:
        cached = _cached(db, text, target)
        if cached:
            return cached

    translate = _llm_translation if target == "zh" else _llm_translation_en
    provider = "llm"
    # One retry: a single failure used to persist the source text as if it were
    # the translation, which is how English ended up in the Chinese column.
    translated = translate(text) or translate(text)
    if not translated and target == "zh":
        provider = "mymemory"
        translated = _request_translation(text)
    if not translated:
        return None

    if db is not None:
        try:
            _store(db, text, translated, provider, target)
            db.flush()
        except Exception:  # noqa: BLE001 - a cache miss must not break ingestion
            db.rollback()
    return translated
