"""Collect per-token list prices from the LiteLLM community catalogue.

The catalogue is the JSON file LiteLLM ships with, mirroring each provider's own
published rate card. It is the only machine-readable, actively maintained price
source we could find that covers many providers at once, so the board is built on
it and every row keeps its `source` URL for verification.

Rates are per token there; the board stores USD per million tokens, because that
is the unit a reader compares in.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.services.ingestion.base import FetchBatch, SourceAdapter

logger = logging.getLogger("techradar.prices")

PRICE_URL = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/"
    "model_prices_and_context_window.json"
)

# Provider keys in the catalogue are deployment channels ("azure", "bedrock",
# "vertex_ai"), not the lab that trained the model. Collapse them so the board
# answers "who sells this model cheapest", not "which cloud SKU is it".
PROVIDER_LABELS = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "google": "Google",
    "gemini": "Google",
    "deepseek": "DeepSeek",
    "xai": "xAI",
    "mistral": "Mistral",
    "cohere": "Cohere",
    "meta": "Meta",
    "groq": "Groq",
    "together_ai": "Together AI",
    "fireworks_ai": "Fireworks AI",
    "deepinfra": "DeepInfra",
    "novita": "Novita",
    "openrouter": "OpenRouter",
    "perplexity": "Perplexity",
    "cerebras": "Cerebras",
    "sambanova": "SambaNova",
    "nvidia_nim": "NVIDIA NIM",
    "azure": "Azure OpenAI",
    "azure_ai": "Azure AI",
    "bedrock": "AWS Bedrock",
    "bedrock_converse": "AWS Bedrock",
    "vertex_ai": "Google Vertex AI",
    "vertex_ai-language-models": "Google Vertex AI",
    "cloudflare": "Cloudflare",
    "vercel_ai_gateway": "Vercel AI Gateway",
    "gmi": "GMI Cloud",
    "empiriolabs": "Empirio Labs",
    # The catalogue keys some channels by deployment detail; collapse each to the
    # brand a reader would recognise, or the board lists one seller many times.
    "perplexity_orchestrator": "Perplexity",
    "vertex_ai-anthropic_models": "Google Vertex AI",
    "vertex_ai-mistral_models": "Google Vertex AI",
    "vertex_ai-llama_models": "Google Vertex AI",
    "vertex_ai-ai21_models": "Google Vertex AI",
    "bedrock_mantle": "AWS Bedrock",
    "databricks": "Databricks",
    "kyma": "Kyma",
    "replicate": "Replicate",
    "aihubmix": "AiHubMix",
    "nebius": "Nebius",
    "xAI": "xAI",
    "github_copilot": "GitHub Copilot",
    "oci": "Oracle OCI",
    "inferenceapis": "InferenceAPIs",
    "wandb": "Weights & Biases",
    "baseten": "Baseten",
    "snowflake": "Snowflake",
    "opencode_go": "OpenCode",
    "dashscope": "Alibaba DashScope",
    "watsonx": "IBM watsonx",
    "qwen_ai_platform": "Alibaba Qwen",
    "qwencloud": "Alibaba Qwen",
    "streamlake": "StreamLake",
    "lambda_ai": "Lambda",
}

# Only chat/reasoning models belong on a token-plan board; embeddings, image and
# audio endpoints are priced per request or per second and would not compare.
CHAT_MODES = {"chat", "completion", "responses"}


class ModelPriceAdapter(SourceAdapter):
    source_key = "model_prices"
    item_type = "price"

    async def fetch(self, cursor: str | None = None) -> FetchBatch:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0), follow_redirects=True) as client:
            response = await self._get(client, PRICE_URL)
        try:
            catalogue: dict[str, Any] = response.json()
        except ValueError:
            return FetchBatch(items=[], request_count=self.requests, notes=["价格目录返回的不是 JSON"])

        items: list[dict[str, Any]] = []
        for key, entry in catalogue.items():
            if not isinstance(entry, dict):
                continue
            if entry.get("mode") not in CHAT_MODES:
                continue
            if not _is_chat_model(key, entry):
                continue
            input_cost = entry.get("input_cost_per_token")
            output_cost = entry.get("output_cost_per_token")
            if not isinstance(input_cost, int | float) or not isinstance(output_cost, int | float):
                continue
            if input_cost <= 0 and output_cost <= 0:
                continue
            provider_key = str(entry.get("litellm_provider") or "")
            if not provider_key:
                continue
            items.append(
                {
                    "model_key": key,
                    "display_name": _display_name(key),
                    "provider": PROVIDER_LABELS.get(provider_key, provider_key),
                    "input_cost_per_token": float(input_cost),
                    "output_cost_per_token": float(output_cost),
                    "context_window": entry.get("max_input_tokens") or entry.get("max_tokens"),
                    "max_output_tokens": entry.get("max_output_tokens"),
                    "supports_function_calling": entry.get("supports_function_calling"),
                    "supports_vision": entry.get("supports_vision"),
                    "source": entry.get("source") or PRICE_URL,
                }
            )
        if not items:
            return FetchBatch(items=[], request_count=self.requests, notes=["价格目录中没有可比的对话模型"])
        return FetchBatch(items=items, request_count=self.requests)


# Families that are priced per token but are not chat models: image generators,
# embedding endpoints and OCR/vision-only pipelines would distort a "cheapest
# tokens" board, which is what a reader is shopping for.
_NON_CHAT_HINTS = (
    "embed", "embedding", "flux", "sdxl", "stable-diffusion", "dall-e", "imagen",
    "whisper", "tts", "ocr", "rerank", "moderation", "guard", "colbert",
    "bge-", "e5-", "gte-", "voyage", "cohere-embed", "text-embedding",
)


def _is_chat_model(key: str, entry: dict[str, Any]) -> bool:
    lowered = key.lower()
    if any(hint in lowered for hint in _NON_CHAT_HINTS):
        return False
    # Vision *inputs* are fine; vision-only output models are image generators.
    output_mods = entry.get("supported_modalities") or []
    if output_mods and "image" in output_mods and "text" not in output_mods:
        return False
    return True


# Deployment prefixes that appear before a dot in Bedrock/Vertex model keys.
_DEPLOY_PREFIXES = {
    "anthropic", "meta", "mistral", "cohere", "ai21", "amazon", "stability",
    "writer", "deepseek", "google", "openai", "nvidia", "qwen", "alibaba",
    "us", "eu", "apac", "global", "us-gov",
}


def _display_name(key: str) -> str:
    """Strip the deployment prefix so one model shows one name across providers.

    Bedrock and Vertex key models as "anthropic.claude-3-5-sonnet-20240620-v1:0"
    or "us.anthropic.claude-..."; the vendor and region are deployment details,
    and keeping them would list the same model many times.
    """
    name = key.split("/")[-1]
    # Bedrock/Vertex prefix the vendor or region with a dot: "anthropic.claude-3",
    # "us.anthropic.claude-3", "eu.mistral.mixtral". Strip only a leading segment
    # that is a known vendor or region -- a blind split on "." would cut
    # "Qwen2.5-Coder" down to "5-Coder".
    while "." in name:
        head, _, rest = name.partition(".")
        if head.lower() in _DEPLOY_PREFIXES:
            name = rest
        else:
            break
    # Drop the Bedrock version suffix ("-v1:0").
    return name.split(":")[0]
