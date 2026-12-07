import hashlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request

from model_capability_store import (
    load_registry,
    save_registry,
    unknown_reasoning_capability,
)
from official_model_catalog import (
    OfficialModelCatalogError,
    _OfficialRedirectError,
    _OfficialRedirectHandler,
    _SOURCE_CONFIG,
    _allowed_url,
    _empty_model,
    _document,
    _parse_documents,
    _parse_google_detail,
    apply_catalog_entry,
    catalog_cache_path,
    catalog_field_source,
    catalog_missing_fields,
    describe_match,
    fetch_public_markdown,
    load_catalog_cache,
    match_catalog_routes,
    match_catalog_model,
    _fetch_full_catalog_detail,
    refresh_catalog,
    refresh_catalog_routes,
    validate_catalog_cache,
)


_FETCHED_AT = "2026-11-29T08:00:00+00:00"
_OPENAI_INDEX = """# All models
## Flagship models
- [GPT-4.1](/api/docs/models/gpt-4.1.md): General model.
"""
_OPENAI_DETAIL = """# GPT-4.1
Model ID: `gpt-4.1`

## Model details
- Input modalities: text, image
- Output modalities: text
- 1,047,576 context window
- Maximum input tokens: 1,000,000
- 32,768 max output tokens

## Endpoints
| Endpoint | Route | Support |
| --- | --- | --- |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |

## Supported features
- structured_outputs
- function_calling
"""
_OPENAI_PRICING = """# Pricing
### Standard pricing data
| Model | Short context input | Short context output | Short context cached input |
| --- | --- | --- | --- |
| gpt-4.1 | $2.00 | $8.00 | $0.50 |
| gpt-4.10 | $9.00 | $19.00 | $0.90 |

### Batch pricing data
| Model | Short context input | Short context output | Short context cached input |
| --- | --- | --- | --- |
| gpt-4.1 | $1.00 | $4.00 | $0.25 |
"""
_ANTHROPIC_INDEX = """# Models overview
| Feature | Claude Sonnet 4.5 | Claude Haiku 4.5 |
| :---- | :---- | :---- |
| Description | Balanced model | Fast model |
| Model page | [Sonnet](https://platform.claude.com/docs/en/models/sonnet-4-5/overview) | [Haiku](https://platform.claude.com/docs/en/models/haiku-4-5/overview) |
| Claude API ID | `claude-sonnet-4-5-20250929` | `claude-haiku-4-5-20251001` |
| Context window | 200K tokens | 200K tokens |
| Max output | 64K tokens | 64K tokens |
| Claude API alias | `claude-sonnet-4-5` | `claude-haiku-4-5` |
"""
_ANTHROPIC_PRICING = """# Pricing
## Model pricing
| Model | Base input tokens | Cache reads | Output tokens |
| --- | --- | --- | --- |
| Claude Sonnet 4.5 | $3.00 / MTok | $0.30 / MTok | $15.00 / MTok |
| Claude Haiku 4.5 (prompts over 200K) | $2.00 / MTok | $0.20 / MTok | $10.00 / MTok |
| Claude Haiku 4.50 | $9.00 / MTok | $0.90 / MTok | $19.00 / MTok |
"""
_GOOGLE_INDEX = """# Gemini models
* [Gemini 3.6 Flash](/docs/models/gemini-3.6-flash)
* General multimodal model.
* `gemini-3.6-flash`
* [Gemini Decision 1](/docs/models/gemini-decision-1)
* Calibrated decisions over shared input.
* `gemini-decision-1`
* [Gemini Embedding 2](/docs/models/gemini-embedding-2)
* Multimodal embeddings.
* `gemini-embedding-2`
"""
_GOOGLE_DECISION = """# Gemini Decision 1
Gemini Decision 1 returns calibrated outcomes with zero output tokens for
up to 1,000 independent questions over shared input up to 262,144 tokens.

## Model code
`gemini-decision-1`
"""
_GOOGLE_EMBEDDING = """# Gemini Embedding 2 model
## gemini-embedding-2
* **Model code**
  `gemini-embedding-2`
* **Inputs** Text, image, video, audio, PDF
  **Output** Text embeddings
* **Input token limit** 8,192
* **Output dimension size** Flexible, supports: 128 - 3072, Recommended: 768, 1536, 3072
"""
_GOOGLE_FLASH_DETAIL = """# Gemini 3.6 Flash
{% callout type="note" %}
Gemini 3.6 Flash (`gemini-3.6-flash`) is a previous-generation Flash model that
remains available for production use. For our newest Flash model, see
[Gemini 3.8 Flash](/docs/models/gemini-3.8-flash).
{% /callout %}

Gemini 3.6 Flash provides sustained intelligence optimized for real-world
tasks at higher speed and lower cost.

{% button href="/try" %}Try in Google AI Studio{% /button %}

## Documentation
## Model code
`gemini-3.6-flash`
* **Inputs** Text, Image, Video, Audio, and PDF
  **Output** Text
* Input token limit: 1,048,576
* Output token limit: 65,536

{% icon name="handyman" /%}Capabilities

{% section %}
[**Audio generation**](/docs/speech-generation)

{% badge type="not-supported" /%}
{% /section %}

{% section %}
[**Function calling**](/docs/function-calling)

{% badge type="supported" /%}
{% /section %}

{% section %}
[**Tool retrieval**](/docs/tool-retrieval)

{% badge label=Supported (Preview) type="supported" /%}
{% /section %}

---

{% icon name="speed" /%}Consumption options

{% section %}
[**Batch API**](/docs/batch-api)

{% badge type="supported" /%}
{% /section %}

---

{% icon name="123" /%}Versions

* Stable: `gemini-3.6-flash`

---

{% icon name="calendar_month" /%}Latest update

* July 2026

---

{% icon name="id_card" /%}Model card

* [Model card](https://deepmind.google/models/model-cards/gemini-3-6-flash/)
"""
_GOOGLE_FLASH_MODEL_CARD = """<!doctype html>
<html>
<head>
<title>Gemini 3.6 Flash - Model Card - Google DeepMind</title>
</head>
<body>
<p>Gemini 3.6 Flash accepts a question and has a token context window of up to 1M.</p>
</body>
</html>
"""
_GOOGLE_FLASH_LINEAGE_MODEL_CARD = """<!doctype html>
<html>
<head>
<title>Gemini 3.7 Flash - Model Card - Google DeepMind</title>
</head>
<body>
<p>Gemini 3.7 Flash is based on Gemini 3.6 Flash.</p>
<p>Gemini 3.7 Flash accepts a question and has a token context window of up to 1M.
Outputs Text, with a 64K token output. Function calling is available.</p>
</body>
</html>
"""
_GOOGLE_SLUG_IDENTITY_DETAIL = """# Deep Research preview
## deep-research-preview-04-2026  {% id="deep-research-preview-04-2026" %}
`deep-research-preview-04-2026`
Preview: `deep-research-preview-04-2026`
"""
_GOOGLE_PRICING = """# Gemini Developer API pricing
## Gemini 3.6 Flash  {% id="gemini-3.6-flash" %}
*[`gemini-3.6-flash`](/docs/models/gemini-3.6-flash)*
{% tabs %}
{% tab title="Standard" %}
{% table %}
* Feature
* Free Tier
* Paid Tier, per 1M tokens in USD

---

* Input price
* Free of charge
* $0.75 through December 31, 2026.
  $1.50 starting January 1, 2027.

---

* Output price (including thinking tokens)
* Free of charge
* $3.75 through December 31, 2026.
  $7.50 starting January 1, 2027.
{% /table %}
{% /tab %}
{% tab title="Batch" %}
{% table %}
* Feature
* Free Tier
* Paid Tier, per 1M tokens in USD

---

* Input price
* Not available
* $0.375 through December 31, 2026.
  $0.75 starting January 1, 2027.
{% /table %}
{% /tab %}
{% /tabs %}

## Gemini Decision 1  {% id="gemini-decision" %}
*[`gemini-decision-1`](/docs/models/gemini-decision-1)*
{% tabs %}
{% tab title="Standard" %}
{% table %}
* Feature
* Free Tier
* Paid Tier, per 1M tokens in USD

---

* Input price (text, image, video, audio, PDF)
* Free of charge
* $0.10

---

* Output price
* Not applicable (0 output tokens)
* Not applicable (0 output tokens)
{% /table %}
{% /tab %}
{% /tabs %}

## Gemini Embedding 2  {% id="gemini-embedding-2" %}
*[`gemini-embedding-2`](/docs/models/gemini-embedding-2)*
{% tabs %}
{% tab title="Standard" %}
{% table %}
* Feature
* Free Tier
* Paid Tier, per 1M tokens in USD

---

* Text input price
* Free of charge
* $0.20

---

* Image input price
* Free of charge
* $0.45 ($0.00012 per image)
{% /table %}
{% /tab %}
{% tab title="Batch" %}
{% table %}
* Feature
* Free Tier
* Paid Tier, per 1M tokens in USD

---

* Text input price
* Not available
* $0.10
{% /table %}
{% /tab %}
{% /tabs %}
"""
_ALIBABA_INDEX = """<!doctype html><html><body><ul>
<li><a href="/zh/model-studio/qwen3-8-max">qwen3.8-max</a></li>
<li><a href="/zh/model-studio/qwen3-8-max">qwen3.8-max</a></li>
<li><a href="/zh/model-studio/deepseek-v4-flash">deepseek-v4-flash</a></li>
<li><a href="/zh/model-studio/model-list-embedding">模型列表-Embedding</a></li>
<li><a href="https://example.invalid/zh/model-studio/qwen3-7-max">qwen3.7-max</a></li>
<li><a href="/zh/model-studio/qwen3-7-max?region=cn">qwen3.7-max</a></li>
</ul></body></html>"""
_ALIBABA_DETAIL = """<!doctype html><html><head>
<meta property="og:title" content="qwen3.8-max"/>
<meta name="description" content="Flagship text and multimodal model."/>
</head><body><h1>qwen3.8-max</h1>
<p>模型调用 ID（<code>model</code> 参数取值）：<code>qwen3.8-max</code></p>
<p>快照版本：<code>qwen3.8-max-0902</code>（别名
<code>qwen3.8-max-2026-09-02</code>）</p>
<table><tr><td>最大输入长度</td><td>991808</td></tr>
<tr><td>最大输出长度</td><td>131072</td></tr>
<tr><td>最大输入长度（思考模式下）</td><td>983616</td></tr>
<tr><td>最大输出长度（思考模式下）</td><td>131072</td></tr>
<tr><td>上下文长度</td><td>1000000</td></tr>
<tr><td>价格</td><td>0.30 元/百万 tokens</td></tr></table>
</body></html>"""
_ALIBABA_PRICING = """<!doctype html><html><body>
<h2>中国内地标准价格</h2>
<table><thead><tr>
<th>模型 ID（Model ID）</th><th>模式</th><th>单次请求的输入 Token 数</th>
<th>输入单价（每百万 Token）</th><th>输出单价（每百万 Token）</th>
</tr></thead><tbody>
<tr><td>qwen3.8-max<blockquote>Batch 调用半价</blockquote></td>
<td>非思考和思考模式</td><td>0&lt;Token≤1M</td><td>12 元</td><td>36 元</td></tr>
<tr><td>qwen3.8-max-0902</td>
<td>非思考和思考模式</td><td>0&lt;Token≤1M</td><td>12 元</td><td>36 元</td></tr>
<tr><td>qwen3.8-max-0902x</td>
<td>非思考和思考模式</td><td>0&lt;Token≤1M</td><td>99 元</td><td>99 元</td></tr>
</tbody></table>
<h2>国际部署价格</h2>
<table><thead><tr>
<th>模型 ID（Model ID）</th><th>服务部署范围</th><th>输入单价（每百万 Token）</th>
<th>输出单价（每百万 Token）</th>
</tr></thead><tbody>
<tr><td>qwen3.8-max</td><td>国际</td><td>14.988 元</td><td>44.965 元</td></tr>
</tbody></table>
</body></html>"""
_ZHIPU_INDEX = """# Documentation
- [GLM-5.3](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.3.md)
"""
_ZHIPU_GLM53 = """# GLM-5.3

## 概览
GLM-5.3 是一款面向复杂文本任务的模型。

## 功能变更
GLM-5.3 目前仅支持处理文本模态信息，支持 1M 上下文窗口，最大输出 Tokens 为 128K。

| 参数 | 说明 |
| --- | --- |
| `reasoning_effort` | `low`, `high`, `max` |

## 如何使用

#### **模型 API**

```json
{"model": "glm-5.3"}
```

| 协议类型 | Base URL |
| --- | --- |
| OpenAI Chat Completion 协议 | `https://open.bigmodel.cn/api/paas/v4` |
| OpenAI Response 协议 | `https://open.bigmodel.cn/api/paas/v4` |
| Anthropic Message 协议 | `https://open.bigmodel.cn/api/anthropic` |

## 能力支持
* Function Calling
* JSON Output
"""
_ZHIPU_GLM53_FLASH = """# GLM-5.3-Flash

## 概览
GLM-5.3-Flash 是一款快速模型。

## 如何使用

#### **模型 API**

**Model Code**：`glm-5.3-flash`/`glm-5.3-flashx`/`glm-5.3-flashx-legal`

```json
{"model": "glm-decoy"}
```

| 协议类型 | Base URL |
| --- | --- |
| OpenAI Chat Completion 协议 | `https://open.bigmodel.cn/api/paas/v4` |
"""
_ZHIPU_PRICING = """# GLM pricing

## 模型推理

| 模型名称 | 上下文 | 输入单价（元/百万 Tokens） | 输出单价（元/百万 Tokens） | 缓存命中（元/百万 Tokens） |
| - | - | - | - | - |
| GLM-5.3 | 1M | 8 | 28 | 2 |
| GLM-5.3-Flash | 1M | 0.8 | 2.8 | 0.23 |
"""
_DEEPSEEK_INDEX = """# Models & Pricing
| MODEL | MODEL | MODEL | deepseek-flash(1) | deepseek-v4-pro |
| --- | --- | --- | --- | --- |
| BASE URL (OpenAI Format) | BASE URL (OpenAI Format) | BASE URL (OpenAI Format) | <https://api.deepseek.com> | <https://api.deepseek.com> |
| MODEL VERSION | MODEL VERSION | MODEL VERSION | DeepSeek-V4.1-Flash-1017 | DeepSeek-V4-Pro-0813 |
| CONTEXT LENGTH | CONTEXT LENGTH | CONTEXT LENGTH | 1M | 1M |
| MAX OUTPUT | MAX OUTPUT | MAX OUTPUT | MAXIMUM: 384K | MAXIMUM: 384K |
| FEATURES | [Responses API](https://api-docs.deepseek.com/guides/responses_api.md) | [Responses API](https://api-docs.deepseek.com/guides/responses_api.md) | ✓ | ✓ |
| FEATURES | [Vision](https://api-docs.deepseek.com/guides/vision.md) | [Vision](https://api-docs.deepseek.com/guides/vision.md) | ✓ | Not supported |
| PRICING | 1M INPUT TOKENS | OFF-PEAK | $0.15 | $0.66 |
| PRICING | 1M OUTPUT TOKENS | PEAK | $0.28 | $2.64 |

## Search & Fetch API Pricing
| Item | Unit | Price |
| --- | --- | --- |
| Search | Per use | $0.01 |

(1) Use `deepseek-flash` as the model name. The legacy names `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` are still accepted, but the corresponding models have been retired, their requests are served by the DeepSeek-V4.1-Flash-1017 model.
"""
_XAI_INDEX = """# Models

### Text API Pricing

| Model | Context | Input / 1M tokens | Cached input / 1M tokens | Output / 1M tokens |
| --- | --- | --- | --- | --- |
| grok-4.7 (< 200k prompt tokens) | 500k | $2.00 | $0.50 | $6.00 |
| grok-4.7 (>= 200k prompt tokens) | 500k | $4.00 | $1.00 | $12.00 |
| grok-4.6 | 500k | $2.00 | $0.50 | $6.00 |

### Image & Video Pricing

| Model | Cost |
| --- | --- |
| grok-imagine-image | $0.02 / image |
"""
_XAI_DETAIL = """# Grok 4.7

SpaceXSI's frontier model for coding, agentic tasks, and knowledge work.

## At a glance

- **Modalities:** text, image -> text
- **Context window:** 500,000 tokens
- **Model name:** `grok-4.7`
- **Aliases:** `grok-4.7-latest`
- **Batch API:** Supported

## Capabilities

- **Function calling:** Yes
- **Structured outputs:** Yes
- **Reasoning:** Yes
- **Reasoning efforts (supported):** `low`, `medium`, `high`, `xhigh`
"""


def _mistral_model_page(
    slug,
    model_ids,
    aliases,
    title,
    description,
    context=None,
    *,
    include_link=True,
):
    url = f"https://docs.mistral.ai/models/{slug}"
    metadata = json.dumps(
        {
            "modelIds": model_ids,
            "aliases": aliases,
            "documentationUrl": url,
        },
        separators=(",", ":"),
    )
    serialized = json.dumps(metadata)
    link = f'<a href="/models/{slug}">{title}</a>' if include_link else ""
    context_markup = (
        f"<p>Context</p><p>{context}</p>" if context is not None else ""
    )
    code_id = model_ids[0] if model_ids else ""
    return (
        '<!DOCTYPE html><html><head>'
        f'<meta property="og:title" content="{title} | Mistral documentation"/>'
        f'<meta name="description" content="{description}"/>'
        "</head><body>"
        f"{link}<h1>{title}</h1>{context_markup}"
        f'<span data-code-inline="true" copy="{code_id}">'
        f"{code_id}</span>"
        f"<script>self.__next_f.push([1,{serialized}])</script>"
        "</body></html>"
    )


_MISTRAL_LARGE = _mistral_model_page(
    "mistral-large-4-0",
    ["mistral-large-4", "mistral-large-4-0", "mistral-large-latest"],
    ["mistral-large-4-0", "mistral-large"],
    "Mistral Large 4",
    "Hybrid instruct and reasoning model.",
    "1M",
)
_MISTRAL_EMBEDDING = _mistral_model_page(
    "codestral-embed-25-05",
    ["codestral-embed-2505", "codestral-embed"],
    ["codestral-embed-25-05", "codestral-embed-2505"],
    "Codestral Embed",
    "Text embedding model for code retrieval.",
    "8K",
)
_MISTRAL_EMBEDDING_CAPABILITY = """<!DOCTYPE html><html><head>
<meta property="og:title" content="Code Embeddings | Mistral documentation"/>
</head><body>
<h1>Codestral Embed API</h1>
<p>Model</p><code>codestral-embed</code>
<h2>Output Dimension</h2>
<p>output_dimension</p>
<p>The output dimension defaults to 1536.</p>
<p>The maximum value of 3072 applies.</p>
<p>It returns 1553, which means that our embedding dimension is 1553.</p>
</body></html>"""
_MISTRAL_RETIRED = _mistral_model_page(
    "mistral-7b-0-1",
    [],
    [],
    "Mistral 7B 0.1",
    "Retired model page without a public API model ID.",
)
_MISTRAL_INDEX = (
    '<!DOCTYPE html><html><body>'
    + _MISTRAL_LARGE
    + _MISTRAL_EMBEDDING
    + _MISTRAL_RETIRED
    + "</body></html>"
)
_MISTRAL_PRICING = """<!DOCTYPE html><html><body>
<h2>Generalist models</h2>
<table>
<thead><tr><th>Model</th><th>Input</th><th>Cached input</th><th>Output</th></tr></thead>
<tbody>
<tr><td><a>Mistral Large 4</a></td><td>$2.00 / 1M tokens</td><td>$0.50 / 1M tokens</td><td>$6.00 / 1M tokens</td></tr>
<tr><td>Codestral Embed</td><td>$0.15 / 1M tokens</td><td>N/A</td><td>N/A</td></tr>
<tr><td>Mistral Large 40</td><td>$9.00 / 1M tokens</td><td>$1.00 / 1M tokens</td><td>$19.00 / 1M tokens</td></tr>
</tbody></table>
</body></html>"""


def _document(provider, kind, url, content):
    return {
        "provider": provider,
        "kind": kind,
        "url": url,
        "fetched_at": _FETCHED_AT,
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "content": content,
    }


def _snapshot(documents):
    return {
        "version": 1,
        "refreshed_at": _FETCHED_AT,
        "documents": documents,
    }


def _base_record():
    return {
        "provider_id": "pool-main",
        "request_model_id": "openai/gpt-4.1",
        "endpoint_sha256": "a" * 64,
        "protocol": "openai-compatible-chat",
        "tokenizer_path": "",
        "tokenizer_sha256": "",
        "context_window_tokens": None,
        "max_output_tokens": None,
        "source_kind": "unknown",
        "source_reference": "",
        "source_checked_at": "",
        "reasoning": unknown_reasoning_capability(),
    }


class _Response(io.BytesIO):
    def __init__(self, url, body):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


class _FixtureOpener:
    def __init__(
        self,
        responses,
        fail_urls=(),
        not_found_urls=(),
        blocked_redirect_urls=(),
    ):
        self.responses = {
            "https://help.aliyun.com/zh/model-studio/model-list-text-generation":
                _ALIBABA_INDEX,
            "https://help.aliyun.com/zh/model-studio/qwen3-8-max":
                _ALIBABA_DETAIL,
            "https://help.aliyun.com/zh/model-studio/model-pricing":
                _ALIBABA_PRICING,
            "https://docs.bigmodel.cn/llms.txt": _ZHIPU_INDEX,
            "https://docs.bigmodel.cn/cn/guide/models/text/glm-5.3.md":
                _ZHIPU_GLM53,
            "https://docs.bigmodel.cn/cn/guide/start/pricing.md":
                _ZHIPU_PRICING,
            **responses,
        }
        self.fail_urls = set(fail_urls)
        self.not_found_urls = set(not_found_urls)
        self.blocked_redirect_urls = set(blocked_redirect_urls)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if request.full_url in self.fail_urls:
            raise URLError("synthetic detail fetch failure")
        if request.full_url in self.not_found_urls:
            raise HTTPError(request.full_url, 404, "Not Found", {}, None)
        if request.full_url in self.blocked_redirect_urls:
            raise _OfficialRedirectError("synthetic cross-host redirect")
        return _Response(request.full_url, self.responses[request.full_url].encode("utf-8"))


class _SequenceOpener:
    def __init__(self, url, body, failures):
        self.url = url
        self.body = body.encode("utf-8")
        self.failures = list(failures)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if self.failures:
            raise self.failures.pop(0)
        return _Response(self.url, self.body)


class OfficialModelCatalogTests(unittest.TestCase):
    def test_google_detail_accepts_only_repeated_exact_slug_identity(self):
        model_id = "deep-research-preview-04-2026"
        detail_url = (
            "https://aistudio.google.com/docs/models/"
            f"{model_id}.md"
        )
        document = {
            "url": detail_url,
            "fetched_at": _FETCHED_AT,
            "sha256": hashlib.sha256(
                _GOOGLE_SLUG_IDENTITY_DETAIL.encode("utf-8")
            ).hexdigest(),
            "content": _GOOGLE_SLUG_IDENTITY_DETAIL,
        }
        model = _empty_model(
            "google",
            model_id,
            "Deep Research preview",
            "",
            detail_url,
            _FETCHED_AT,
        )

        parsed = _parse_google_detail(model, document)

        self.assertTrue(parsed["identity_verified"])
        self.assertEqual(parsed["model_id"], model_id)
        self.assertEqual(parsed["source_document_sha256"], document["sha256"])

        mismatched_cases = (
            (
                "different URL slug",
                {
                    **document,
                    "url": (
                        "https://aistudio.google.com/docs/models/"
                        "other-model.md"
                    ),
                },
            ),
            (
                "different heading ID",
                {
                    **document,
                    "content": _GOOGLE_SLUG_IDENTITY_DETAIL.replace(
                        f'id="{model_id}"',
                        'id="other-model"',
                    ),
                },
            ),
            (
                "missing exact code",
                {
                    **document,
                    "content": _GOOGLE_SLUG_IDENTITY_DETAIL.replace(
                        f"`{model_id}`",
                        "`different-model`",
                    ),
                },
            ),
        )
        for label, invalid_document in mismatched_cases:
            with self.subTest(label=label):
                invalid_model = _empty_model(
                    "google",
                    model_id,
                    "Deep Research preview",
                    "",
                    detail_url,
                    _FETCHED_AT,
                )
                with self.assertRaises(OfficialModelCatalogError):
                    _parse_google_detail(invalid_model, invalid_document)

    def test_google_detail_rejects_a_conflicting_explicit_model_code(self):
        model_id = "lyria-3-pro-preview"
        document = {
            "url": f"https://aistudio.google.com/docs/models/{model_id}.md",
            "fetched_at": _FETCHED_AT,
            "sha256": "a" * 64,
            "content": (
                "# Lyria 3 Pro preview\n"
                "## Model code\n"
                "`lyria-3-clip-preview`\n"
                "Preview: `lyria-3-pro-preview`\n"
            ),
        }
        model = _empty_model(
            "google",
            model_id,
            "Lyria 3 Pro preview",
            "",
            document["url"],
            _FETCHED_AT,
        )

        with self.assertRaisesRegex(
            OfficialModelCatalogError,
            "does not match",
        ):
            _parse_google_detail(model, document)

    def test_alibaba_public_catalog_verifies_call_id_and_keeps_mode_conflicts_unknown(self):
        index_url = (
            "https://help.aliyun.com/zh/model-studio/"
            "model-list-text-generation"
        )
        detail_url = "https://help.aliyun.com/zh/model-studio/qwen3-8-max"
        index = _document("alibaba", "index", index_url, _ALIBABA_INDEX)
        detail = _document("alibaba", "detail", detail_url, _ALIBABA_DETAIL)
        pricing = _document(
            "alibaba",
            "pricing",
            "https://help.aliyun.com/zh/model-studio/model-pricing",
            _ALIBABA_PRICING,
        )

        indexed = _parse_documents([index])
        self.assertEqual([model["model_id"] for model in indexed], ["qwen3.8-max"])
        self.assertFalse(indexed[0]["identity_verified"])

        models = _parse_documents([index, detail, pricing])
        self.assertEqual(len(models), 1)
        model = models[0]
        self.assertTrue(model["identity_verified"])
        self.assertEqual(model["provider"], "alibaba")
        self.assertEqual(model["model_id"], "qwen3.8-max")
        self.assertIn("qwen3.8-max-0902", model["aliases"])
        self.assertIn("qwen3.8-max-2026-09-02", model["aliases"])
        self.assertEqual(model["context_window_tokens"], 1_000_000)
        self.assertIsNone(model["max_input_tokens"])
        self.assertEqual(model["max_output_tokens"], 131_072)
        self.assertEqual(
            model["field_coverage"]["fields"]["pricing"]["status"],
            "parsed",
        )
        self.assertEqual(
            model["pricing"][0]["columns"],
            [
                "模型 ID（Model ID）",
                "模式",
                "单次请求的输入 Token 数",
                "输入单价（每百万 Token）",
                "输出单价（每百万 Token）",
            ],
        )
        self.assertEqual(
            model["field_coverage"]["fields"]["max_input_tokens"]["status"],
            "source-only",
        )
        self.assertEqual(
            match_catalog_model(
                "alibaba/qwen3.8-max-2026-09-02",
                models,
            )["status"],
            "matched",
        )

        mismatched = _document(
            "alibaba",
            "detail",
            detail_url,
            _ALIBABA_DETAIL.replace(
                "qwen3.8-max</code></p>",
                "qwen3.7-max</code></p>",
            ),
        )
        rejected = _parse_documents([index, mismatched])[0]
        self.assertFalse(rejected["identity_verified"])
        self.assertEqual(rejected["detail_status"], "unrecognized")

        fallback_detail = _document(
            "alibaba",
            "detail",
            detail_url,
            _ALIBABA_DETAIL.replace(
                "<p>模型调用 ID（<code>model</code> 参数取值）："
                "<code>qwen3.8-max</code></p>",
                "<p>qwen3.8-max 模型的推理服务供应商为阿里云百炼。</p>",
            ),
        )
        fallback = _parse_documents([index, fallback_detail])[0]
        self.assertTrue(fallback["identity_verified"])
        self.assertEqual(fallback["detail_status"], "parsed")

        wrong_supplier = _document(
            "alibaba",
            "detail",
            detail_url,
            _ALIBABA_DETAIL.replace(
                "<p>模型调用 ID（<code>model</code> 参数取值）："
                "<code>qwen3.8-max</code></p>",
                "<p>qwen3.8-max 模型的推理服务供应商为其他服务商。</p>",
            ),
        )
        rejected_fallback = _parse_documents([index, wrong_supplier])[0]
        self.assertFalse(rejected_fallback["identity_verified"])
        self.assertEqual(rejected_fallback["detail_status"], "unrecognized")

    def test_zhipu_public_docs_require_explicit_api_model_id(self):
        index_url = "https://docs.bigmodel.cn/llms.txt"
        detail_url = (
            "https://docs.bigmodel.cn/cn/guide/models/text/glm-5.3.md"
        )
        index = _document("zhipu", "index", index_url, _ZHIPU_INDEX)
        detail = _document("zhipu", "detail", detail_url, _ZHIPU_GLM53)
        pricing = _document(
            "zhipu",
            "pricing",
            "https://docs.bigmodel.cn/cn/guide/start/pricing.md",
            _ZHIPU_PRICING,
        )

        models = _parse_documents([index, detail, pricing])
        self.assertEqual(len(models), 1)
        model = models[0]
        self.assertTrue(model["identity_verified"])
        self.assertEqual(model["model_id"], "glm-5.3")
        self.assertEqual(model["context_window_tokens"], 1_000_000)
        self.assertEqual(model["max_output_tokens"], 128_000)
        self.assertEqual(model["input_modalities"], ["text"])
        self.assertEqual(model["output_modalities"], [])
        self.assertEqual(
            model["supported_endpoints"],
            [
                "OpenAI Chat Completion 协议",
                "OpenAI Response 协议",
                "Anthropic Message 协议",
            ],
        )
        self.assertIn(
            "reasoning_effort: low, high, max",
            model["supported_features"],
        )
        self.assertIn("Function Calling", model["supported_features"])
        self.assertEqual(
            model["field_coverage"]["fields"]["pricing"]["status"],
            "parsed",
        )
        self.assertEqual(
            model["pricing"][0]["rows"],
            [["GLM-5.3", "1M", "8", "28", "2"]],
        )
        self.assertEqual(
            match_catalog_model("glm/glm-5.3", models)["status"],
            "matched",
        )
        unavailable_api_index = _document(
            "zhipu",
            "index",
            index_url,
            (
                "- [GLM-5.4]"
                "(https://docs.bigmodel.cn/cn/guide/models/glm-5.4.md)\n"
            ),
        )
        unavailable_api_detail = _document(
            "zhipu",
            "detail",
            "https://docs.bigmodel.cn/cn/guide/models/glm-5.4.md",
            "# GLM-5.4\n\n模型 API 将在完成安全评估后开放。\n",
        )
        not_registered = _parse_documents(
            [unavailable_api_index, unavailable_api_detail]
        )[0]
        self.assertFalse(not_registered["identity_verified"])
        self.assertEqual(not_registered["detail_status"], "unrecognized")
        self.assertEqual(
            match_catalog_routes(
                {
                    "glm": {
                        "request_model_id": "glm-5.4",
                        "expected_kind": "generation",
                    }
                },
                [not_registered],
            )[0]["status"],
            "matched",
        )
        self.assertEqual(
            describe_match(
                match_catalog_model("glm-5.4", [not_registered]),
                "glm-5.4",
            )[0],
            "identity_unverified",
        )

    def test_zhipu_model_code_field_expands_grouped_api_ids_only(self):
        index_url = "https://docs.bigmodel.cn/llms.txt"
        detail_url = (
            "https://docs.bigmodel.cn/cn/guide/models/vlm/"
            "glm-5.3-flash.md"
        )
        index = _document(
            "zhipu",
            "index",
            index_url,
            f"- [GLM-5.3-Flash]({detail_url})\n",
        )
        detail = _document(
            "zhipu",
            "detail",
            detail_url,
            _ZHIPU_GLM53_FLASH,
        )
        pricing = _document(
            "zhipu",
            "pricing",
            "https://docs.bigmodel.cn/cn/guide/start/pricing.md",
            _ZHIPU_PRICING,
        )

        models = _parse_documents([index, detail, pricing])
        self.assertEqual(
            {model["model_id"] for model in models},
            {
                "glm-5.3-flash",
                "glm-5.3-flashx",
                "glm-5.3-flashx-legal",
            },
        )
        self.assertTrue(all(model["identity_verified"] for model in models))
        self.assertTrue(
            all(model["detail_status"] == "parsed" for model in models)
        )
        self.assertEqual({model["docs_url"] for model in models}, {detail_url})
        by_id = {model["model_id"]: model for model in models}
        for model_id, model in by_id.items():
            self.assertEqual(
                match_catalog_model(
                    f"glm/{model_id}",
                    models,
                )["status"],
                "matched",
            )
        self.assertEqual(
            by_id["glm-5.3-flash"]["field_coverage"]["fields"]["pricing"][
                "status"
            ],
            "parsed",
        )
        for model_id in {"glm-5.3-flashx", "glm-5.3-flashx-legal"}:
            self.assertEqual(by_id[model_id]["pricing"], [])
            self.assertEqual(
                by_id[model_id]["field_coverage"]["fields"]["pricing"][
                    "status"
                ],
                "unknown",
            )

    def test_provider_pricing_matches_only_official_ids_and_documented_aliases(self):
        documents = [
            _document(
                "alibaba",
                "index",
                "https://help.aliyun.com/zh/model-studio/model-list-text-generation",
                _ALIBABA_INDEX,
            ),
            _document(
                "alibaba",
                "detail",
                "https://help.aliyun.com/zh/model-studio/qwen3-8-max",
                _ALIBABA_DETAIL,
            ),
            _document(
                "alibaba",
                "pricing",
                "https://help.aliyun.com/zh/model-studio/model-pricing",
                _ALIBABA_PRICING,
            ),
            _document("zhipu", "index", "https://docs.bigmodel.cn/llms.txt", _ZHIPU_INDEX),
            _document(
                "zhipu",
                "detail",
                "https://docs.bigmodel.cn/cn/guide/models/text/glm-5.3.md",
                _ZHIPU_GLM53,
            ),
            _document(
                "zhipu",
                "pricing",
                "https://docs.bigmodel.cn/cn/guide/start/pricing.md",
                _ZHIPU_PRICING,
            ),
        ]

        models = _parse_documents(documents)
        by_provider = {model["provider"]: model for model in models}
        alibaba = by_provider["alibaba"]
        zhipu = by_provider["zhipu"]

        self.assertEqual(alibaba["field_coverage"]["fields"]["pricing"]["status"], "parsed")
        self.assertEqual(len(alibaba["pricing"]), 2)
        self.assertEqual(
            [row[0].split()[0] for table in alibaba["pricing"] for row in table["rows"]],
            ["qwen3.8-max", "qwen3.8-max-0902", "qwen3.8-max"],
        )
        self.assertEqual(
            alibaba["pricing"][0]["rows"],
            [
                [
                    "qwen3.8-max Batch 调用半价",
                    "非思考和思考模式",
                    "0<Token≤1M",
                    "12 元",
                    "36 元",
                ],
                ["qwen3.8-max-0902", "非思考和思考模式", "0<Token≤1M", "12 元", "36 元"],
            ],
        )
        self.assertEqual(zhipu["field_coverage"]["fields"]["pricing"]["status"], "parsed")
        self.assertEqual(zhipu["pricing"][0]["rows"], [["GLM-5.3", "1M", "8", "28", "2"]])

    def test_anthropic_deepseek_xai_and_mistral_pricing_keep_exact_model_rows(self):
        documents = [
            _document(
                "anthropic",
                "index",
                "https://platform.claude.com/docs/en/models/overview.md",
                _ANTHROPIC_INDEX,
            ),
            _document(
                "anthropic",
                "pricing",
                "https://platform.claude.com/docs/en/about-claude/pricing.md",
                _ANTHROPIC_PRICING,
            ),
            _document(
                "deepseek",
                "index",
                "https://api-docs.deepseek.com/quick_start/pricing.md",
                _DEEPSEEK_INDEX,
            ),
            _document(
                "xai",
                "index",
                "https://docs.grok.com/developers/models",
                _XAI_INDEX,
            ),
            _document(
                "xai",
                "detail",
                "https://docs.grok.com/developers/models/grok-4.7.md",
                _XAI_DETAIL,
            ),
            _document("mistral", "index", "https://docs.mistral.ai/models", _MISTRAL_INDEX),
            _document(
                "mistral",
                "detail",
                "https://docs.mistral.ai/models/mistral-large-4-0",
                _MISTRAL_LARGE,
            ),
            _document(
                "mistral",
                "pricing",
                "https://docs.mistral.ai/inference/pricing",
                _MISTRAL_PRICING,
            ),
        ]

        models = _parse_documents(documents)
        selected = {
            (model["provider"], model["model_id"]): model
            for model in models
        }
        sonnet = selected[("anthropic", "claude-sonnet-4-5-20250929")]
        deepseek_flash = selected[("deepseek", "deepseek-flash")]
        deepseek_pro = selected[("deepseek", "deepseek-v4-pro")]
        grok = selected[("xai", "grok-4.7")]
        mistral_large = selected[("mistral", "mistral-large-4")]

        self.assertEqual(
            sonnet["pricing"][0]["rows"],
            [["Claude Sonnet 4.5", "$3.00 / MTok", "$0.30 / MTok", "$15.00 / MTok"]],
        )
        self.assertNotIn(
            "Claude Haiku 4.50",
            [
                value
                for table in sonnet["pricing"]
                for row in table["rows"]
                for value in row
            ],
        )
        self.assertEqual(
            deepseek_flash["pricing"][0]["rows"],
            [
                ["1M INPUT TOKENS", "OFF-PEAK", "$0.15"],
                ["1M OUTPUT TOKENS", "PEAK", "$0.28"],
            ],
        )
        self.assertEqual(
            deepseek_pro["pricing"][0]["rows"],
            [
                ["1M INPUT TOKENS", "OFF-PEAK", "$0.66"],
                ["1M OUTPUT TOKENS", "PEAK", "$2.64"],
            ],
        )
        self.assertEqual(
            grok["pricing"][0]["rows"],
            [
                ["grok-4.7 (< 200k prompt tokens)", "500k", "$2.00", "$0.50", "$6.00"],
                ["grok-4.7 (>= 200k prompt tokens)", "500k", "$4.00", "$1.00", "$12.00"],
            ],
        )
        self.assertEqual(
            mistral_large["pricing"][0]["rows"],
            [[
                "Mistral Large 4",
                "$2.00 / 1M tokens",
                "$0.50 / 1M tokens",
                "$6.00 / 1M tokens",
            ]],
        )
        for model in (sonnet, deepseek_flash, deepseek_pro, grok, mistral_large):
            coverage = model["field_coverage"]["fields"]["pricing"]
            self.assertEqual(coverage["status"], "parsed")
            self.assertEqual(len(coverage["source_sha256"]), 1)
            self.assertIn(
                coverage["source_sha256"][0],
                {source["sha256"] for source in model["source_documents"]},
            )

    def test_refresh_fetches_only_public_markdown_and_verifies_exact_openai_id(self):
        urls = {
            "https://developers.openai.com/api/docs/models/all.md": _OPENAI_INDEX,
            "https://developers.openai.com/api/docs/models/gpt-4.1.md": _OPENAI_DETAIL,
            "https://developers.openai.com/api/docs/pricing.md": _OPENAI_PRICING,
            "https://platform.claude.com/docs/en/models/overview.md": _ANTHROPIC_INDEX,
            "https://aistudio.google.com/docs/models.md": _GOOGLE_INDEX,
            "https://api-docs.deepseek.com/quick_start/pricing.md": _DEEPSEEK_INDEX,
            "https://docs.grok.com/developers/models": _XAI_INDEX,
            "https://docs.mistral.ai/models": _MISTRAL_INDEX,
            "https://docs.mistral.ai/inference/pricing": _MISTRAL_PRICING,
        }
        opener = _FixtureOpener(urls)
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            catalog = refresh_catalog(profile_path, "gpt-4.1", opener=opener)
            cached = validate_catalog_cache(
                json.loads(
                    catalog_cache_path(profile_path).read_text(encoding="utf-8")
                )
            )

        self.assertEqual(cached["refreshed_at"], catalog["refreshed_at"])
        self.assertEqual(len(opener.requests), 10)
        for request, timeout in opener.requests:
            headers = {name.lower(): value for name, value in request.header_items()}
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(timeout, 20)
            self.assertNotIn("authorization", headers)
            self.assertNotIn("cookie", headers)
            self.assertNotIn("x-api-key", headers)
        match = match_catalog_model("gpt-4.1", catalog["models"])
        self.assertEqual(match["status"], "matched")
        model = match["matches"][0]["model"]
        self.assertTrue(model["identity_verified"])
        self.assertEqual(model["max_input_tokens"], 1_000_000)
        self.assertEqual(model["context_window_tokens"], 1_047_576)
        self.assertEqual(model["max_output_tokens"], 32_768)
        self.assertEqual(model["supported_endpoints"], ["Responses"])
        self.assertEqual(
            [table["schedule"] for table in model["pricing"]],
            ["Standard pricing data", "Batch pricing data"],
        )
        self.assertEqual(
            model["pricing"][0]["rows"],
            [["gpt-4.1", "$2.00", "$8.00", "$0.50"]],
        )
        self.assertEqual(
            model["pricing"][1]["rows"],
            [["gpt-4.1", "$1.00", "$4.00", "$0.25"]],
        )
        self.assertEqual(
            model["field_coverage"]["fields"]["pricing"]["status"],
            "parsed",
        )
        self.assertEqual(
            {source["kind"] for source in model["source_documents"]},
            {"index", "detail", "pricing"},
        )
        self.assertEqual(
            next(
                source["sha256"]
                for source in model["source_documents"]
                if source["kind"] == "pricing"
            ),
            catalog["documents"][-1]["sha256"],
        )
        self.assertIn(
            _OPENAI_PRICING,
            next(
                document["content"]
                for document in catalog["documents"]
                if document["kind"] == "pricing"
            ),
        )
        self.assertEqual(len(cached["models"]), len(catalog["models"]))

    def test_refresh_matches_all_route_kinds_and_caches_unique_details_once(self):
        openai_detail_url = (
            "https://developers.openai.com/api/docs/models/gpt-4.1.md"
        )
        decision_detail_url = (
            "https://aistudio.google.com/docs/models/gemini-decision-1.md"
        )
        embedding_detail_url = (
            "https://aistudio.google.com/docs/models/gemini-embedding-2.md"
        )
        flash_detail_url = (
            "https://aistudio.google.com/docs/models/gemini-3.6-flash.md"
        )
        urls = {
            "https://developers.openai.com/api/docs/models/all.md": _OPENAI_INDEX,
            openai_detail_url: _OPENAI_DETAIL,
            "https://developers.openai.com/api/docs/pricing.md": _OPENAI_PRICING,
            "https://platform.claude.com/docs/en/models/overview.md": _ANTHROPIC_INDEX,
            "https://aistudio.google.com/docs/models.md": _GOOGLE_INDEX,
            flash_detail_url: _GOOGLE_FLASH_DETAIL,
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/": (
                _GOOGLE_FLASH_MODEL_CARD
            ),
            "https://deepmind.google/models/model-cards/gemini-3-7-flash/": (
                _GOOGLE_FLASH_LINEAGE_MODEL_CARD
            ),
            "https://ai.google.dev/gemini-api/docs/pricing.md": _GOOGLE_PRICING,
            "https://docs.bigmodel.cn/cn/guide/start/pricing.md": (
                _ZHIPU_PRICING
            ),
            "https://api-docs.deepseek.com/quick_start/pricing.md": _DEEPSEEK_INDEX,
            "https://docs.grok.com/developers/models": _XAI_INDEX,
            "https://docs.mistral.ai/models": _MISTRAL_INDEX,
            decision_detail_url: _GOOGLE_DECISION,
            embedding_detail_url: _GOOGLE_EMBEDDING,
        }
        opener = _FixtureOpener(urls)
        routes = {
            "main": {
                "request_model_id": "gpt-4.1",
                "expected_kind": "generation",
            },
            "google-generation": {
                "request_model_id": "gemini-3.6-flash",
                "expected_kind": "generation",
            },
            "@decision": {
                "request_model_id": "models/gemini-decision-1",
                "expected_kind": "decision",
            },
            "@embedding": {
                "request_model_id": "gemini-embedding-2",
                "expected_kind": "embedding",
            },
            "wrong-generation-kind": {
                "request_model_id": "gemini-decision-1",
                "expected_kind": "generation",
            },
            "unmatched": {
                "request_model_id": "channel/model-that-is-not-listed",
                "expected_kind": "generation",
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            with patch(
                "official_model_catalog._now",
                return_value=_FETCHED_AT,
            ):
                catalog = refresh_catalog_routes(
                    profile_path,
                    routes,
                    opener=opener,
                )
            cached = load_catalog_cache(profile_path)

            self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")

        matches = {result["route_id"]: result for result in catalog["route_matches"]}
        self.assertEqual(len(opener.requests), 16)
        self.assertEqual(matches["main"]["status"], "matched")
        self.assertEqual(matches["main"]["model"]["detail_status"], "parsed")
        self.assertEqual(matches["google-generation"]["status"], "matched")
        flash = matches["google-generation"]["model"]
        self.assertEqual(flash["detail_status"], "parsed")
        self.assertIn("previous-generation", flash["description"])
        self.assertIn("remains available for production use", flash["description"])
        self.assertIn("Gemini 3.8 Flash", flash["description"])
        self.assertIn("higher speed and lower cost", flash["description"])
        self.assertIn("Stable version: gemini-3.6-flash.", flash["description"])
        self.assertIn("Latest update: July 2026.", flash["description"])
        self.assertIn(
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
            flash["description"],
        )
        self.assertIn(
            "Gemini 3.7 Flash is based on Gemini 3.6 Flash",
            flash["description"],
        )
        self.assertIn("context up to 1M and output 64K", flash["description"])
        self.assertIn("Reference only", flash["description"])
        self.assertEqual(
            flash["related_model_reference"]["model_id"],
            "gemini-3.7-flash",
        )
        self.assertEqual(flash["max_input_tokens"], 1_048_576)
        self.assertEqual(flash["max_output_tokens"], 65_536)
        self.assertEqual(
            catalog_field_source(flash, "max_output_tokens")["reference"],
            flash_detail_url,
        )
        self.assertEqual(
            flash["input_modalities"],
            ["text", "image", "video", "audio", "pdf"],
        )
        self.assertEqual(flash["output_modalities"], ["text"])
        self.assertEqual(flash["context_window_tokens"], 1_000_000)
        self.assertEqual(
            catalog_field_source(flash, "context_window_tokens")["reference"],
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
        )
        model_card_source = next(
            source
            for source in flash["source_documents"]
            if source["kind"] == "model_card"
        )
        self.assertEqual(
            flash["field_coverage"]["fields"]["context_window_tokens"][
                "source_sha256"
            ],
            [model_card_source["sha256"]],
        )
        lineage_url = (
            "https://deepmind.google/models/model-cards/gemini-3-7-flash/"
        )
        lineage_source = next(
            source
            for source in flash["source_documents"]
            if source["url"] == lineage_url
        )
        self.assertEqual(
            flash["related_model_reference"]["sha256"],
            lineage_source["sha256"],
        )
        description_sources = flash["field_coverage"]["fields"]["description"][
            "source_sha256"
        ]
        self.assertIn(lineage_source["sha256"], description_sources)
        feature_sources = flash["field_coverage"]["fields"]["supported_features"][
            "source_sha256"
        ]
        self.assertNotIn(lineage_source["sha256"], feature_sources)
        capability_record = _base_record()
        capability_record["request_model_id"] = "gemini-3.6-flash"
        applied_capability = apply_catalog_entry(capability_record, flash)
        self.assertEqual(
            applied_capability["context_window_tokens"],
            1_000_000,
        )
        self.assertEqual(
            applied_capability["field_sources"]["context_window_tokens"][
                "reference"
            ],
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
        )
        self.assertEqual(
            applied_capability["field_sources"]["context_window_tokens"][
                "kind"
            ],
            "model_card",
        )
        prior_capability = {
            **applied_capability,
            "field_sources": {
                **applied_capability["field_sources"],
                "context_window_tokens": {
                    "kind": "official_docs",
                    "reference": "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
                    "checked_at": "2026-11-28",
                },
            },
        }
        refreshed_capability = apply_catalog_entry(prior_capability, flash)
        self.assertEqual(
            refreshed_capability["context_window_tokens"],
            1_000_000,
        )
        self.assertEqual(
            refreshed_capability["field_sources"]["context_window_tokens"][
                "kind"
            ],
            "model_card",
        )
        self.assertEqual(
            refreshed_capability["field_sources"]["context_window_tokens"][
                "checked_at"
            ],
            "2026-11-29",
        )
        self.assertEqual(
            applied_capability["max_input_tokens"],
            1_048_576,
        )
        self.assertEqual(
            applied_capability["field_sources"]["max_input_tokens"][
                "reference"
            ],
            "https://aistudio.google.com/docs/models/gemini-3.6-flash.md",
        )
        self.assertNotIn("Try in Google AI Studio", flash["description"])
        self.assertEqual(
            flash["supported_features"],
            [
                "Capability: Audio generation: not supported",
                "Capability: Function calling: supported",
                "Capability: Tool retrieval: supported (preview)",
                "Consumption: Batch API: supported",
            ],
        )
        self.assertEqual(
            [table["schedule"] for table in flash["pricing"]],
            ["Standard", "Batch"],
        )
        self.assertEqual(
            flash["pricing"][0]["rows"][0],
            [
                "Input price",
                "Free of charge",
                "$0.75 through December 31, 2026. $1.50 starting January 1, 2027.",
            ],
        )
        self.assertEqual(
            flash["field_coverage"]["fields"]["pricing"]["status"],
            "parsed",
        )
        self.assertEqual(matches["@decision"]["status"], "matched")
        self.assertEqual(matches["@decision"]["model"]["model_kind"], "decision")
        self.assertEqual(matches["@decision"]["model"]["detail_status"], "parsed")
        self.assertEqual(
            matches["@decision"]["model"]["pricing"][0]["rows"],
            [
                [
                    "Input price (text, image, video, audio, PDF)",
                    "Free of charge",
                    "$0.10",
                ],
                [
                    "Output price",
                    "Not applicable (0 output tokens)",
                    "Not applicable (0 output tokens)",
                ],
            ],
        )
        self.assertEqual(matches["@embedding"]["status"], "matched")
        self.assertEqual(matches["@embedding"]["model"]["model_kind"], "embedding")
        self.assertEqual(matches["@embedding"]["model"]["detail_status"], "parsed")
        embedding = matches["@embedding"]["model"]
        self.assertEqual(
            [table["schedule"] for table in embedding["pricing"]],
            ["Standard", "Batch"],
        )
        self.assertEqual(
            embedding["pricing"][0]["rows"][0],
            ["Text input price", "Free of charge", "$0.20"],
        )
        self.assertEqual(matches["wrong-generation-kind"]["status"], "kind_mismatch")
        self.assertEqual(matches["unmatched"]["status"], "unmatched")
        self.assertEqual(
            sum(document["kind"] == "detail" for document in cached["documents"]),
            4,
        )
        self.assertEqual(
            sum(document["kind"] == "pricing" for document in cached["documents"]),
            2,
        )
        for request, timeout in opener.requests:
            headers = {name.lower(): value for name, value in request.header_items()}
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(timeout, 20)
            self.assertNotIn("authorization", headers)
            self.assertNotIn("cookie", headers)
            self.assertNotIn("x-api-key", headers)

    def test_route_scan_fetches_every_matched_model_detail(self):
        model_ids = [f"model-{index}" for index in range(6)]
        index = "# All models\n" + "".join(
            f"- [{model_id}](/api/docs/models/{model_id}.md): Synthetic.\n"
            for model_id in model_ids
        )
        urls = {
            "https://developers.openai.com/api/docs/models/all.md": index,
            "https://platform.claude.com/docs/en/models/overview.md": _ANTHROPIC_INDEX,
            "https://aistudio.google.com/docs/models.md": _GOOGLE_INDEX,
            "https://api-docs.deepseek.com/quick_start/pricing.md": _DEEPSEEK_INDEX,
            "https://developers.openai.com/api/docs/pricing.md": _OPENAI_PRICING,
            "https://docs.grok.com/developers/models": _XAI_INDEX,
            "https://docs.mistral.ai/models": _MISTRAL_INDEX,
        }
        for model_id in model_ids:
            urls[
                f"https://developers.openai.com/api/docs/models/{model_id}.md"
            ] = f"# {model_id}\nModel ID: `{model_id}`\n"
        routes = {
            f"slot-{index}": {
                "request_model_id": model_id,
                "expected_kind": "generation",
            }
            for index, model_id in enumerate(model_ids)
        }
        opener = _FixtureOpener(urls)

        with tempfile.TemporaryDirectory() as directory:
            catalog = refresh_catalog_routes(
                Path(directory) / "api-pool.json",
                routes,
                opener=opener,
            )

        self.assertEqual(len(opener.requests), 15)
        self.assertEqual(len(catalog["documents"]), 15)
        self.assertEqual(
            sum(document["kind"] == "detail" for document in catalog["documents"]),
            6,
        )
        self.assertEqual(
            sum(document["kind"] == "pricing" for document in catalog["documents"]),
            1,
        )
        self.assertTrue(
            all(result["status"] == "matched" for result in catalog["route_matches"])
        )
        self.assertEqual(
            [
                result["model"]["detail_status"]
                for result in catalog["route_matches"]
            ],
            ["parsed"] * 6,
        )

    def test_google_model_card_must_match_detail_model_before_copying_context(self):
        card = _GOOGLE_FLASH_MODEL_CARD.replace(
            "Gemini 3.6 Flash",
            "Gemini 3.8 Flash",
        )
        documents = [
            _document(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                _GOOGLE_INDEX,
            ),
            _document(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-3.6-flash.md",
                _GOOGLE_FLASH_DETAIL,
            ),
            _document(
                "google",
                "model_card",
                "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
                card,
            ),
        ]
        catalog = validate_catalog_cache(_snapshot(documents))
        result = match_catalog_model("gemini-3.6-flash", catalog["models"])
        model = result["matches"][0]["model"]

        self.assertEqual(model["detail_status"], "parsed")
        self.assertEqual(model["model_card_status"], "unrecognized")
        self.assertIsNone(model["context_window_tokens"])

    def test_google_lineage_reference_must_prove_exact_model_relationship(self):
        card = _GOOGLE_FLASH_LINEAGE_MODEL_CARD.replace(
            "Gemini 3.7 Flash is based on Gemini 3.6 Flash.",
            "Gemini 3.7 Flash is based on Gemini 3.5 Flash.",
        )
        documents = [
            _document(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                _GOOGLE_INDEX,
            ),
            _document(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-3.6-flash.md",
                _GOOGLE_FLASH_DETAIL,
            ),
            _document(
                "google",
                "model_card",
                "https://deepmind.google/models/model-cards/gemini-3-6-flash/",
                _GOOGLE_FLASH_MODEL_CARD,
            ),
            _document(
                "google",
                "model_card",
                "https://deepmind.google/models/model-cards/gemini-3-7-flash/",
                card,
            ),
        ]
        catalog = validate_catalog_cache(_snapshot(documents))
        result = match_catalog_model("gemini-3.6-flash", catalog["models"])
        model = result["matches"][0]["model"]
        lineage_sha = next(
            item["sha256"]
            for item in documents
            if item["url"].endswith("gemini-3-7-flash/")
        )

        self.assertNotIn(
            "Gemini 3.7 Flash is based on Gemini 3.6 Flash",
            model["description"],
        )
        self.assertNotIn("related_model_reference", model)
        self.assertNotIn(
            lineage_sha,
            model["field_coverage"]["fields"]["supported_features"][
                "source_sha256"
            ],
        )

    def test_full_catalog_refresh_fetches_unique_index_details_with_bounded_cache(self):
        index_urls = {
            "openai": "https://developers.openai.com/api/docs/models/all.md",
            "anthropic": "https://platform.claude.com/docs/en/models/overview.md",
            "google": "https://aistudio.google.com/docs/models.md",
            "alibaba": (
                "https://help.aliyun.com/zh/model-studio/"
                "model-list-text-generation"
            ),
            "zhipu": "https://docs.bigmodel.cn/llms.txt",
            "deepseek": "https://api-docs.deepseek.com/quick_start/pricing.md",
            "xai": "https://docs.grok.com/developers/models",
            "mistral": "https://docs.mistral.ai/models",
        }
        detail_urls = {
            ("openai", "gpt-4.1"): (
                "https://developers.openai.com/api/docs/models/gpt-4.1.md"
            ),
            ("openai", "gpt-4.1-mini"): (
                "https://developers.openai.com/api/docs/models/gpt-4.1-mini.md"
            ),
            ("anthropic", "claude-sonnet-4-5"): (
                "https://platform.claude.com/docs/en/models/sonnet-4-5/overview"
            ),
            ("google", "gemini-3.6-flash"): (
                "https://aistudio.google.com/docs/models/gemini-3.6-flash.md"
            ),
            ("google", "gemini-decision-1"): (
                "https://aistudio.google.com/docs/models/gemini-decision-1.md"
            ),
            ("google", "gemini-embedding-2"): (
                "https://aistudio.google.com/docs/models/gemini-embedding-2.md"
            ),
            ("xai", "grok-4.7"): (
                "https://docs.grok.com/developers/models/grok-4.7.md"
            ),
            ("mistral", "codestral-embed"): (
                "https://docs.mistral.ai/models/codestral-embed"
            ),
        }
        models = [
            {
                "provider": provider,
                "model_id": model_id,
                "aliases": [],
                "model_kind": model_kind,
                "identity_verified": True,
                "detail_status": "parsed",
                "details_url": detail_url,
                "docs_url": detail_url,
            }
            for (provider, model_id), detail_url in detail_urls.items()
            for model_kind in (
                ["embedding"]
                if model_id == "codestral-embed"
                else ["generation"]
            )
        ]
        models.append(
            {
                "provider": "deepseek",
                "model_id": "deepseek-v4-pro",
                "aliases": [],
                "model_kind": "generation",
                "identity_verified": True,
                "detail_status": "parsed",
                "details_url": index_urls["deepseek"],
                "docs_url": index_urls["deepseek"],
            }
        )
        detail_models = list(models)
        urls = {
            index_urls["openai"]: _OPENAI_INDEX,
            index_urls["anthropic"]: _ANTHROPIC_INDEX,
            index_urls["google"]: _GOOGLE_INDEX,
            index_urls["alibaba"]: _ALIBABA_INDEX,
            "https://help.aliyun.com/zh/model-studio/model-pricing": (
                _ALIBABA_PRICING
            ),
            index_urls["zhipu"]: _ZHIPU_INDEX,
            index_urls["deepseek"]: _DEEPSEEK_INDEX,
            index_urls["xai"]: _XAI_INDEX,
            index_urls["mistral"]: _MISTRAL_INDEX,
            "https://developers.openai.com/api/docs/pricing.md": _OPENAI_PRICING,
            "https://platform.claude.com/docs/en/about-claude/pricing.md": (
                "# Anthropic pricing\n"
            ),
            "https://ai.google.dev/gemini-api/docs/pricing.md": _GOOGLE_PRICING,
            "https://docs.bigmodel.cn/cn/guide/start/pricing.md": (
                _ZHIPU_PRICING
            ),
            "https://docs.mistral.ai/inference/pricing": _MISTRAL_PRICING,
            "https://docs.mistral.ai/inference/embeddings/code-embeddings": (
                "# codestral-embed\nOutput dimensions: 3072\n"
            ),
        }
        for provider, model_id, detail_url in (
            (provider, model_id, detail_url)
            for (provider, model_id), detail_url in detail_urls.items()
        ):
            urls[detail_url] = f"# {model_id}\nModel ID: `{model_id}`\n"
        unavailable_detail_url = detail_urls[("mistral", "codestral-embed")]
        blocked_redirect_url = detail_urls[("openai", "gpt-4.1-mini")]
        urls.pop(unavailable_detail_url, None)
        urls.pop(blocked_redirect_url, None)
        opener = _FixtureOpener(
            urls,
            not_found_urls={unavailable_detail_url},
            blocked_redirect_urls={blocked_redirect_url},
        )
        routes = {
            "main": {
                "request_model_id": "gpt-4.1",
                "expected_kind": "generation",
            },
            "@codestral": {
                "request_model_id": "codestral-embed",
                "expected_kind": "embedding",
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            def parse_models(documents):
                kinds_by_url = {
                    document["url"]: document["kind"]
                    for document in documents
                }
                return [
                    {
                        **model,
                        "detail_status": (
                            "unavailable"
                            if kinds_by_url.get(model["details_url"])
                            == "detail_unavailable"
                            else "parsed"
                        ),
                        "detail_fetch_status": (
                            (
                                "HTTP 404"
                                if model["details_url"] == unavailable_detail_url
                                else "blocked_redirect"
                            )
                            if kinds_by_url.get(model["details_url"])
                            == "detail_unavailable"
                            else ""
                        ),
                    }
                    for model in detail_models
                ]

            with patch(
                "official_model_catalog._parse_documents",
                side_effect=parse_models,
            ):
                catalog = refresh_catalog_routes(
                    profile_path,
                    routes,
                    opener=opener,
                    include_all_model_details=True,
                )
                cache_path = catalog_cache_path(profile_path)
                original_cache = cache_path.read_bytes()

                limited_opener = _FixtureOpener(urls)
                with (
                    patch(
                        "official_model_catalog._parse_documents",
                        side_effect=parse_models,
                    ),
                    patch("official_model_catalog._MAX_DOCUMENTS", 17),
                    self.assertRaisesRegex(
                        OfficialModelCatalogError,
                        "document budget exceeded",
                    ),
                ):
                    refresh_catalog_routes(
                        profile_path,
                        routes,
                        opener=limited_opener,
                        include_all_model_details=True,
                    )
                self.assertEqual(cache_path.read_bytes(), original_cache)

                quick_opener = _FixtureOpener(urls)
                quick_catalog = refresh_catalog_routes(
                    profile_path,
                    {
                        "main": {
                            "request_model_id": "gpt-4.1",
                            "expected_kind": "generation",
                        }
                    },
                    opener=quick_opener,
                )

        requested_urls = [request.full_url for request, _ in opener.requests]
        self.assertEqual(len(requested_urls), 25)
        self.assertEqual(len(set(requested_urls)), 23)
        self.assertEqual(
            requested_urls.count(blocked_redirect_url),
            3,
        )
        self.assertEqual(
            {
                url
                for url in requested_urls
                if requested_urls.count(url) > 1
            },
            {blocked_redirect_url},
        )
        self.assertEqual(
            set(requested_urls),
            set(urls) | {unavailable_detail_url, blocked_redirect_url},
        )
        self.assertEqual(len(limited_opener.requests), 8)
        self.assertEqual(len(quick_opener.requests), 10)
        document_kinds = {
            kind: sum(document["kind"] == kind for document in catalog["documents"])
            for kind in (
                "index",
                "detail",
                "detail_unavailable",
                "capability",
                "pricing",
            )
        }
        self.assertEqual(
            document_kinds,
            {
                "index": 8,
                "detail": 6,
                "detail_unavailable": 2,
                "capability": 1,
                "pricing": 6,
            },
        )
        quick_document_kinds = {
            kind: sum(
                document["kind"] == kind
                for document in quick_catalog["documents"]
            )
            for kind in (
                "index",
                "detail",
                "detail_unavailable",
                "capability",
                "pricing",
            )
        }
        self.assertEqual(quick_document_kinds, document_kinds)
        self.assertEqual(len(quick_catalog["models"]), 9)
        self.assertEqual(len(catalog["models"]), 9)
        self.assertEqual(catalog["route_matches"][0]["status"], "matched")
        self.assertEqual(
            catalog["route_matches"][0]["model"]["model_id"],
            "gpt-4.1",
        )
        codestral_match = next(
            result
            for result in catalog["route_matches"]
            if result["route_id"] == "@codestral"
        )
        self.assertEqual(codestral_match["model"]["detail_status"], "unavailable")
        self.assertEqual(
            codestral_match["model"]["detail_fetch_status"],
            "HTTP 404",
        )
        blocked_match = next(
            model
            for model in catalog["models"]
            if model["model_id"] == "gpt-4.1-mini"
        )
        self.assertEqual(blocked_match["detail_status"], "unavailable")
        self.assertEqual(
            blocked_match["detail_fetch_status"],
            "blocked_redirect",
        )
        self.assertEqual(
            next(
                document["content"]
                for document in catalog["documents"]
                if document["url"] == blocked_redirect_url
            ),
            "blocked_redirect",
        )

    def test_full_catalog_detail_retries_blocked_redirect_without_following_it(self):
        detail_url = "https://developers.openai.com/api/docs/models/gpt-4.1.md"
        opener = _SequenceOpener(
            detail_url,
            _OPENAI_DETAIL,
            [_OfficialRedirectError("synthetic cross-host redirect")],
        )

        with patch("official_model_catalog.time.sleep") as sleep:
            document = _fetch_full_catalog_detail(
                "openai",
                detail_url,
                opener,
                _FETCHED_AT,
            )

        self.assertEqual(document["kind"], "detail")
        self.assertEqual(document["url"], detail_url)
        self.assertEqual(document["content"], _OPENAI_DETAIL)
        self.assertEqual(
            [request.full_url for request, _ in opener.requests],
            [detail_url, detail_url],
        )
        sleep.assert_called_once_with(0.2)

    def test_failed_detail_refresh_preserves_existing_cache(self):
        detail_url = "https://developers.openai.com/api/docs/models/gpt-4.1.md"
        urls = {
            "https://developers.openai.com/api/docs/models/all.md": _OPENAI_INDEX,
            detail_url: _OPENAI_DETAIL,
            "https://platform.claude.com/docs/en/models/overview.md": _ANTHROPIC_INDEX,
            "https://aistudio.google.com/docs/models.md": _GOOGLE_INDEX,
            "https://api-docs.deepseek.com/quick_start/pricing.md": _DEEPSEEK_INDEX,
            "https://developers.openai.com/api/docs/pricing.md": _OPENAI_PRICING,
            "https://docs.grok.com/developers/models": _XAI_INDEX,
            "https://docs.mistral.ai/models": _MISTRAL_INDEX,
        }
        routes = {
            "main": {
                "request_model_id": "gpt-4.1",
                "expected_kind": "generation",
            }
        }
        failing_opener = _FixtureOpener(urls, fail_urls={detail_url})

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            refresh_catalog(profile_path, "gpt-4.1", opener=_FixtureOpener(urls))
            cache_path = catalog_cache_path(profile_path)
            existing_cache = cache_path.read_bytes()

            with self.assertRaises(OfficialModelCatalogError):
                refresh_catalog(profile_path, "gpt-4.1", opener=failing_opener)
            self.assertEqual(cache_path.read_bytes(), existing_cache)

            with self.assertRaises(OfficialModelCatalogError):
                refresh_catalog_routes(profile_path, routes, opener=failing_opener)
            self.assertEqual(cache_path.read_bytes(), existing_cache)

            with patch("official_model_catalog._MAX_CACHE_BYTES", 1024):
                with self.assertRaises(OfficialModelCatalogError):
                    refresh_catalog_routes(
                        profile_path,
                        routes,
                        opener=_FixtureOpener(urls),
                    )
            self.assertEqual(cache_path.read_bytes(), existing_cache)

            failed_pricing = _FixtureOpener(
                urls,
                fail_urls={"https://developers.openai.com/api/docs/pricing.md"},
            )
            with self.assertRaises(OfficialModelCatalogError):
                refresh_catalog(profile_path, "gpt-4.1", opener=failed_pricing)
            self.assertEqual(cache_path.read_bytes(), existing_cache)

    def test_route_matcher_rejects_invalid_descriptors(self):
        for expected_kind in ("unsupported", []):
            with self.subTest(expected_kind=expected_kind):
                with self.assertRaises(OfficialModelCatalogError):
                    match_catalog_routes(
                        {
                            "main": {
                                "request_model_id": "gpt-4.1",
                                "expected_kind": expected_kind,
                            }
                        },
                        [],
                    )

    def test_google_catalog_keeps_decision_and_embedding_fields_distinct(self):
        documents = [
            _document(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                _GOOGLE_INDEX,
            ),
            _document(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-decision-1.md",
                _GOOGLE_DECISION,
            ),
            _document(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-embedding-2.md",
                _GOOGLE_EMBEDDING,
            ),
        ]
        catalog = validate_catalog_cache(_snapshot(documents))
        decision = match_catalog_model("models/gemini-decision-1", catalog["models"])
        embedding = match_catalog_model("gemini-embedding-2", catalog["models"])

        self.assertEqual(decision["status"], "matched")
        decision_model = decision["matches"][0]["model"]
        self.assertEqual(decision_model["model_kind"], "decision")
        self.assertEqual(decision_model["max_input_tokens"], 262_144)
        self.assertEqual(decision_model["max_output_tokens"], 0)
        self.assertEqual(embedding["status"], "matched")
        embedding_model = embedding["matches"][0]["model"]
        self.assertEqual(embedding_model["model_kind"], "embedding")
        self.assertEqual(embedding_model["max_input_tokens"], 8_192)
        self.assertEqual(embedding_model["context_window_tokens"], None)
        self.assertEqual(embedding_model["output_dimension_min"], 128)
        self.assertEqual(embedding_model["output_dimension_max"], 3_072)
        self.assertEqual(
            embedding_model["output_dimension_recommended"], [768, 1536, 3072]
        )

    def test_unparsed_field_coverage_ignores_unrelated_index_models(self):
        documents = [
            _document(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                _GOOGLE_INDEX
                + "\n## Gemini Other\nContext window: 2,000,000 tokens.\n",
            ),
            _document(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-embedding-2.md",
                _GOOGLE_EMBEDDING,
            ),
        ]
        catalog = validate_catalog_cache(_snapshot(documents))
        result = match_catalog_model("gemini-embedding-2", catalog["models"])
        model = result["matches"][0]["model"]

        self.assertIsNone(model["context_window_tokens"])
        coverage = model["field_coverage"]["fields"]["context_window_tokens"]
        self.assertEqual(coverage["status"], "unknown")
        self.assertEqual(coverage["source_sha256"], [])

    def test_anthropic_exact_ids_aliases_and_documented_limits(self):
        documents = [
            _document(
                "anthropic",
                "index",
                "https://platform.claude.com/docs/en/models/overview.md",
                _ANTHROPIC_INDEX,
            )
        ]
        catalog = validate_catalog_cache(_snapshot(documents))
        official = match_catalog_model(
            "claude-sonnet-4-5-20250929", catalog["models"]
        )
        alias = match_catalog_model("claude-sonnet-4-5", catalog["models"])

        self.assertEqual(official["status"], "matched")
        model = official["matches"][0]["model"]
        self.assertEqual(model["context_window_tokens"], 200_000)
        self.assertEqual(model["max_output_tokens"], 64_000)
        self.assertIsNone(model["max_input_tokens"])
        self.assertEqual(alias["status"], "matched")
        self.assertEqual(catalog_field_source(model)["kind"], "official_docs")

    def test_deepseek_public_index_identity_limits_features_and_aliases(self):
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document(
                        "deepseek",
                        "index",
                        "https://api-docs.deepseek.com/quick_start/pricing.md",
                        _DEEPSEEK_INDEX,
                    )
                ]
            )
        )
        canonical = match_catalog_model("deepseek-flash", catalog["models"])
        alias = match_catalog_model("deepseek-v4-flash", catalog["models"])
        namespaced = match_catalog_model(
            "deepseek/deepseek-v4-flash-vision-exp", catalog["models"]
        )
        self.assertEqual(canonical["status"], "matched")
        model = canonical["matches"][0]["model"]
        self.assertEqual(model["model_id"], "deepseek-flash")
        self.assertEqual(model["detail_status"], "parsed")
        self.assertEqual(model["description"], "DeepSeek-V4.1-Flash-1017")
        self.assertEqual(model["context_window_tokens"], 1_000_000)
        self.assertEqual(model["max_output_tokens"], 384_000)
        self.assertIsNone(model["max_input_tokens"])
        self.assertEqual(model["input_modalities"], ["text", "image"])
        self.assertEqual(model["supported_endpoints"], ["Responses API"])
        self.assertEqual(alias["status"], "matched")
        self.assertEqual(alias["matches"][0]["basis"], "documented alias")
        self.assertEqual(namespaced["status"], "matched")
        self.assertEqual(namespaced["matches"][0]["basis"], "documented alias")
        self.assertEqual(
            catalog_field_source(model)["reference"],
            "https://api-docs.deepseek.com/quick_start/pricing.md",
        )
        self.assertIn("1M INPUT TOKENS", catalog["documents"][0]["content"])

    def test_deepseek_model_table_schema_change_fails_closed(self):
        malformed = _DEEPSEEK_INDEX.replace(
            "| CONTEXT LENGTH | CONTEXT LENGTH | CONTEXT LENGTH | 1M | 1M |",
            "| CONTEXT LENGTH | 1M | 1M |",
        )
        with self.assertRaises(OfficialModelCatalogError):
            validate_catalog_cache(
                _snapshot(
                    [
                        _document(
                            "deepseek",
                            "index",
                            "https://api-docs.deepseek.com/quick_start/pricing.md",
                            malformed,
                        )
                    ]
                )
            )

    def test_xai_official_text_model_index_and_detail_are_exactly_parsed(self):
        index_url = "https://docs.grok.com/developers/models"
        detail_url = "https://docs.grok.com/developers/models/grok-4.7.md"
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document("xai", "index", index_url, _XAI_INDEX),
                    _document("xai", "detail", detail_url, _XAI_DETAIL),
                ]
            )
        )
        exact = match_catalog_model("grok-4.7", catalog["models"])
        namespaced = match_catalog_model("xai/grok-4.7", catalog["models"])
        unrelated_namespace = match_catalog_model(
            "google/grok-4.7", catalog["models"]
        )

        self.assertEqual(exact["status"], "matched")
        model = exact["matches"][0]["model"]
        self.assertTrue(model["identity_verified"])
        self.assertEqual(model["detail_status"], "parsed")
        self.assertEqual(model["display_name"], "Grok 4.7")
        self.assertEqual(
            model["description"],
            "SpaceXSI's frontier model for coding, agentic tasks, and knowledge work.",
        )
        self.assertEqual(model["aliases"], ["grok-4.7-latest"])
        self.assertEqual(model["context_window_tokens"], 500_000)
        self.assertEqual(model["input_modalities"], ["text", "image"])
        self.assertEqual(model["output_modalities"], ["text"])
        self.assertEqual(
            model["supported_endpoints"], ["Batch API: supported"]
        )
        self.assertIn("Reasoning: Yes", model["supported_features"])
        self.assertEqual(namespaced["status"], "matched")
        self.assertEqual(
            namespaced["matches"][0]["basis"],
            "known vendor namespace suffix",
        )
        self.assertEqual(unrelated_namespace["status"], "unmatched")
        self.assertEqual(
            {source["kind"] for source in model["source_documents"]},
            {"index", "detail"},
        )
        self.assertIn("Cached input / 1M tokens", catalog["documents"][0]["content"])
        self.assertNotIn(
            "grok-imagine-image",
            {item["model_id"] for item in catalog["models"]},
        )

    def test_xai_rejects_conflicting_tier_context_values(self):
        conflicting = _XAI_INDEX.replace(
            "| grok-4.7 (>= 200k prompt tokens) | 500k |",
            "| grok-4.7 (>= 200k prompt tokens) | 250k |",
        )
        with self.assertRaisesRegex(
            OfficialModelCatalogError,
            "context values conflict",
        ):
            validate_catalog_cache(
                _snapshot(
                    [
                        _document(
                            "xai",
                            "index",
                            "https://docs.grok.com/developers/models",
                            conflicting,
                        )
                    ]
                )
            )

    def test_mistral_html_catalog_parses_explicit_ids_aliases_and_route_kinds(self):
        index_url = "https://docs.mistral.ai/models"
        large_url = "https://docs.mistral.ai/models/mistral-large-4-0"
        embedding_url = "https://docs.mistral.ai/models/codestral-embed-25-05"
        capability_url = (
            "https://docs.mistral.ai/inference/embeddings/code-embeddings"
        )
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document("mistral", "index", index_url, _MISTRAL_INDEX),
                    _document("mistral", "detail", large_url, _MISTRAL_LARGE),
                    _document(
                        "mistral",
                        "detail",
                        embedding_url,
                        _MISTRAL_EMBEDDING,
                    ),
                    _document(
                        "mistral",
                        "capability",
                        capability_url,
                        _MISTRAL_EMBEDDING_CAPABILITY,
                    ),
                ]
            )
        )
        canonical = match_catalog_model("mistral-large-4", catalog["models"])
        alias = match_catalog_model("mistral-large-latest", catalog["models"])
        namespaced = match_catalog_model(
            "mistral/mistral-large-4", catalog["models"]
        )
        wrong_namespace = match_catalog_model(
            "xai/mistral-large-4", catalog["models"]
        )
        retired = match_catalog_model("mistral-7b-0-1", catalog["models"])
        embedding = match_catalog_model(
            "codestral-embed-25-05", catalog["models"]
        )

        self.assertEqual(canonical["status"], "matched")
        large = canonical["matches"][0]["model"]
        self.assertTrue(large["identity_verified"])
        self.assertEqual(large["detail_status"], "parsed")
        self.assertEqual(large["display_name"], "Mistral Large 4")
        self.assertEqual(large["description"], "Hybrid instruct and reasoning model.")
        self.assertEqual(large["aliases"], ["mistral-large", "mistral-large-4-0", "mistral-large-latest"])
        self.assertEqual(large["context_window_tokens"], 1_000_000)
        self.assertEqual(alias["status"], "matched")
        self.assertEqual(alias["matches"][0]["basis"], "documented alias")
        self.assertEqual(namespaced["status"], "matched")
        self.assertEqual(wrong_namespace["status"], "unmatched")
        self.assertEqual(retired["status"], "unmatched")
        self.assertEqual(embedding["status"], "matched")
        self.assertEqual(
            embedding["matches"][0]["model"]["model_kind"],
            "embedding",
        )
        self.assertEqual(
            embedding["matches"][0]["model"]["output_modalities"],
            ["embedding"],
        )
        embedding_model = embedding["matches"][0]["model"]
        self.assertIsNone(embedding_model["output_dimension_min"])
        self.assertEqual(embedding_model["output_dimension_max"], 3072)
        self.assertEqual(embedding_model["output_dimension_recommended"], [])
        self.assertEqual(
            embedding_model["capability_status"],
            "conflicting_default",
        )
        coverage = embedding_model["field_coverage"]["fields"]
        self.assertEqual(coverage["output_dimension_max"]["status"], "parsed")
        self.assertEqual(
            coverage["output_dimension_recommended"]["status"],
            "source-only",
        )
        self.assertEqual(coverage["output_dimension_min"]["status"], "unknown")
        self.assertIn(
            capability_url,
            {source["url"] for source in embedding_model["source_documents"]},
        )
        self.assertEqual(
            {
                source["url"]
                for source in large["source_documents"]
            },
            {index_url, large_url},
        )
        self.assertEqual(len(catalog["documents"][0]["sha256"]), 64)

    def test_route_scan_fetches_model_specific_mistral_embedding_capability(self):
        capability_url = (
            "https://docs.mistral.ai/inference/embeddings/code-embeddings"
        )
        detail_url = "https://docs.mistral.ai/models/codestral-embed-25-05"
        urls = {
            "https://developers.openai.com/api/docs/models/all.md": _OPENAI_INDEX,
            "https://platform.claude.com/docs/en/models/overview.md": _ANTHROPIC_INDEX,
            "https://aistudio.google.com/docs/models.md": _GOOGLE_INDEX,
            "https://api-docs.deepseek.com/quick_start/pricing.md": _DEEPSEEK_INDEX,
            "https://docs.grok.com/developers/models": _XAI_INDEX,
            "https://docs.mistral.ai/models": _MISTRAL_INDEX,
            "https://docs.mistral.ai/inference/pricing": _MISTRAL_PRICING,
            detail_url: _MISTRAL_EMBEDDING,
            capability_url: _MISTRAL_EMBEDDING_CAPABILITY,
        }
        opener = _FixtureOpener(urls)
        routes = {
            "embedding": {
                "request_model_id": "codestral-embed",
                "expected_kind": "embedding",
            }
        }

        with tempfile.TemporaryDirectory() as directory:
            catalog = refresh_catalog_routes(
                Path(directory) / "api-pool.json",
                routes,
                opener=opener,
            )

        result = catalog["route_matches"][0]
        model = result["model"]
        self.assertEqual(len(opener.requests), 11)
        self.assertEqual(result["status"], "matched")
        self.assertEqual(model["detail_status"], "parsed")
        self.assertEqual(model["capability_status"], "conflicting_default")
        self.assertIsNone(model["output_dimension_min"])
        self.assertEqual(model["output_dimension_max"], 3072)
        self.assertEqual(model["output_dimension_recommended"], [])
        self.assertEqual(
            {item["kind"] for item in model["source_documents"]},
            {"index", "detail", "capability", "pricing"},
        )
        for request, _ in opener.requests:
            headers = {name.lower() for name, _ in request.header_items()}
            self.assertNotIn("authorization", headers)
            self.assertNotIn("cookie", headers)
            self.assertNotIn("x-api-key", headers)

    def test_mistral_embedding_capability_identity_mismatch_keeps_dimensions_unknown(self):
        wrong_capability = _MISTRAL_EMBEDDING_CAPABILITY.replace(
            "codestral-embed",
            "unrelated-embed",
        )
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document(
                        "mistral",
                        "index",
                        "https://docs.mistral.ai/models",
                        _MISTRAL_INDEX,
                    ),
                    _document(
                        "mistral",
                        "detail",
                        "https://docs.mistral.ai/models/codestral-embed-25-05",
                        _MISTRAL_EMBEDDING,
                    ),
                    _document(
                        "mistral",
                        "capability",
                        "https://docs.mistral.ai/inference/embeddings/code-embeddings",
                        wrong_capability,
                    ),
                ]
            )
        )
        match = match_catalog_model("codestral-embed", catalog["models"])
        model = match["matches"][0]["model"]

        self.assertEqual(match["status"], "matched")
        self.assertEqual(model["capability_status"], "unrecognized")
        self.assertIsNone(model["output_dimension_max"])

    def test_mistral_detail_id_mismatch_stays_unregistrable(self):
        mismatched_detail = _mistral_model_page(
            "mistral-large-4-0",
            ["another-model"],
            [],
            "Mistral Large 4",
            "Synthetic mismatch.",
            "1M",
            include_link=False,
        )
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document(
                        "mistral",
                        "index",
                        "https://docs.mistral.ai/models",
                        _MISTRAL_INDEX,
                    ),
                    _document(
                        "mistral",
                        "detail",
                        "https://docs.mistral.ai/models/mistral-large-4-0",
                        mismatched_detail,
                    ),
                ]
            )
        )
        match = match_catalog_model("mistral-large-4", catalog["models"])
        self.assertEqual(match["status"], "matched")
        self.assertFalse(match["matches"][0]["model"]["identity_verified"])
        self.assertEqual(
            match["matches"][0]["model"]["detail_status"],
            "unrecognized",
        )

    def test_mapping_is_exact_or_known_namespace_only(self):
        documents = [
            _document(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                _GOOGLE_INDEX,
            )
        ]
        models = validate_catalog_cache(_snapshot(documents))["models"]
        self.assertEqual(
            match_catalog_model("google/gemini-decision-1", models)["status"],
            "matched",
        )
        self.assertEqual(
            match_catalog_model("xai/gemini-decision-1", models)["status"],
            "unmatched",
        )
        self.assertEqual(match_catalog_model("gemini-decision", models)["status"], "unmatched")
        self.assertEqual(match_catalog_model("vendor/gemini-decision-1", models)["status"], "unmatched")

    def test_public_page_requests_reject_unapproved_hosts_and_redirects(self):
        with self.assertRaises(OfficialModelCatalogError):
            fetch_public_markdown(
                "openai", "https://api.openai.com/v1/models"
            )
        google_pricing = "https://ai.google.dev/gemini-api/docs/pricing.md"
        opener = _FixtureOpener({google_pricing: _GOOGLE_PRICING})
        self.assertEqual(
            fetch_public_markdown("google", google_pricing, opener=opener),
            _GOOGLE_PRICING,
        )
        handler = _OfficialRedirectHandler("developers.openai.com")
        with self.assertRaises(URLError):
            handler.redirect_request(
                Request("https://developers.openai.com/api/docs/models/all.md"),
                None,
                302,
                "Found",
                {},
                "https://example.org/collect",
            )
        google_redirects = _OfficialRedirectHandler(
            {"ai.google.dev", "aistudio.google.com"}
        )
        redirected = google_redirects.redirect_request(
            Request("https://ai.google.dev/gemini-api/docs/pricing.md"),
            None,
            301,
            "Moved Permanently",
            {},
            "https://aistudio.google.com/docs/pricing",
        )
        self.assertEqual(
            redirected.full_url,
            "https://aistudio.google.com/docs/pricing",
        )
        xai_hosts = _SOURCE_CONFIG["xai"]["hosts"]
        self.assertEqual(
            _SOURCE_CONFIG["xai"]["index_url"],
            "https://docs.grok.com/developers/models",
        )
        self.assertTrue(
            _allowed_url("xai", "https://docs.x.ai/developers/models")
        )
        self.assertTrue(
            _allowed_url(
                "xai",
                "https://docs.grok.com/developers/models",
            )
        )
        self.assertFalse(
            _allowed_url("xai", "https://grok.com/developers/models")
        )
        xai_redirects = _OfficialRedirectHandler(xai_hosts)
        xai_redirect = xai_redirects.redirect_request(
            Request("https://docs.x.ai/developers/models"),
            None,
            301,
            "Moved Permanently",
            {},
            "https://docs.grok.com/developers/models",
        )
        self.assertEqual(
            xai_redirect.full_url,
            "https://docs.grok.com/developers/models",
        )
        with self.assertRaises(URLError):
            xai_redirects.redirect_request(
                Request("https://docs.x.ai/developers/models"),
                None,
                301,
                "Moved Permanently",
                {},
                "https://example.org/developers/models",
            )

    def test_public_page_retries_transient_transport_and_http_failures(self):
        url = "https://developers.openai.com/api/docs/models/all.md"
        opener = _SequenceOpener(
            url,
            _OPENAI_INDEX,
            [
                URLError("synthetic TLS interruption"),
                HTTPError(url, 503, "temporarily unavailable", {}, io.BytesIO()),
            ],
        )

        with patch("official_model_catalog.time.sleep") as sleep:
            result = fetch_public_markdown("openai", url, opener=opener)

        self.assertEqual(result, _OPENAI_INDEX)
        self.assertEqual(len(opener.requests), 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.2, 0.4])

    def test_public_page_does_not_retry_permanent_http_failures(self):
        url = "https://developers.openai.com/api/docs/models/all.md"
        opener = _SequenceOpener(
            url,
            _OPENAI_INDEX,
            [HTTPError(url, 404, "not found", {}, io.BytesIO())],
        )

        with patch("official_model_catalog.time.sleep") as sleep:
            with self.assertRaisesRegex(OfficialModelCatalogError, "HTTP 404"):
                fetch_public_markdown("openai", url, opener=opener)

        self.assertEqual(len(opener.requests), 1)
        sleep.assert_not_called()

    def test_public_page_does_not_retry_rejected_redirects(self):
        url = "https://developers.openai.com/api/docs/models/all.md"
        opener = _SequenceOpener(
            url,
            _OPENAI_INDEX,
            [_OfficialRedirectError("redirect outside allowlist")],
        )

        with patch("official_model_catalog.time.sleep") as sleep:
            with self.assertRaisesRegex(
                OfficialModelCatalogError,
                "redirected outside approved hosts",
            ):
                fetch_public_markdown("openai", url, opener=opener)

        self.assertEqual(len(opener.requests), 1)
        sleep.assert_not_called()

    def test_catalog_cache_rejects_modified_content(self):
        item = _document(
            "google",
            "index",
                "https://aistudio.google.com/docs/models.md",
            _GOOGLE_INDEX,
        )
        item["content"] += "tampered"
        with self.assertRaises(OfficialModelCatalogError):
            validate_catalog_cache(_snapshot([item]))

    def test_public_fields_keep_per_field_provenance_without_guessing_tokenizer(self):
        catalog = validate_catalog_cache(
            _snapshot(
                [
                    _document(
                        "openai",
                        "index",
                        "https://developers.openai.com/api/docs/models/all.md",
                        _OPENAI_INDEX,
                    ),
                    _document(
                        "openai",
                        "detail",
                        "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                        _OPENAI_DETAIL,
                    ),
                ]
            )
        )
        model = match_catalog_model("gpt-4.1", catalog["models"])["matches"][0]["model"]
        applied = apply_catalog_entry(_base_record(), model)
        another = _base_record()
        another["provider_id"] = "pool-other"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            save_registry([applied, another], path)
            loaded = load_registry(path)

        self.assertEqual(loaded[0]["context_window_tokens"], 1_047_576)
        self.assertEqual(loaded[0]["max_input_tokens"], 1_000_000)
        self.assertEqual(loaded[0]["max_output_tokens"], 32_768)
        self.assertIsNone(loaded[0]["field_sources"]["tokenizer"])
        for field in (
            "context_window_tokens",
            "max_input_tokens",
            "max_output_tokens",
        ):
            self.assertEqual(
                loaded[0]["field_sources"][field]["reference"],
                "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            )
        self.assertIsNone(loaded[1]["field_sources"]["max_input_tokens"])
        self.assertIn("tokenizer", catalog_missing_fields(model))

    def test_import_never_overwrites_existing_capability_values(self):
        model = {
            "identity_verified": True,
            "model_id": "gemini-decision-1",
            "source_url": "https://aistudio.google.com/docs/models.md",
            "checked_at": "2026-11-29",
            "context_window_tokens": 200_000,
            "max_input_tokens": 150_000,
            "max_output_tokens": 32_000,
        }
        existing = _base_record()
        existing.update(
            {
                "context_window_tokens": 100_000,
                "max_input_tokens": 90_000,
                "max_output_tokens": 16_000,
                "official_model_id": "",
            }
        )
        result = apply_catalog_entry(existing, model)
        self.assertEqual(result["context_window_tokens"], 100_000)
        self.assertEqual(result["max_input_tokens"], 90_000)
        self.assertEqual(result["max_output_tokens"], 16_000)
        self.assertEqual(result["official_model_id"], "gemini-decision-1")

    def test_conflicting_official_mapping_is_rejected(self):
        existing = _base_record()
        existing["official_model_id"] = "some-other-model"
        model = {
            "identity_verified": True,
            "model_id": "gpt-4.1",
            "source_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            "checked_at": "2026-11-29",
            "context_window_tokens": 100_000,
            "max_input_tokens": None,
            "max_output_tokens": 10_000,
        }
        with self.assertRaises(OfficialModelCatalogError):
            apply_catalog_entry(existing, model)

    def test_v3_registry_migrates_to_v5_only_on_save(self):
        v3 = {
            **_base_record(),
            "official_model_id": "gpt-4.1",
            "field_sources": {
                "tokenizer": None,
                "context_window_tokens": None,
                "max_output_tokens": None,
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(
                json.dumps({"version": 3, "records": [v3]}),
                encoding="utf-8",
            )
            self.assertEqual(load_registry(path)[0]["official_model_id"], "gpt-4.1")
            save_registry(load_registry(path), path)
            encoded = json.loads(path.read_text(encoding="utf-8"))
            loaded = load_registry(path)
        self.assertEqual(encoded["version"], 5)
        self.assertEqual(loaded[0]["official_model_id"], "gpt-4.1")
        self.assertIn("max_input_tokens", loaded[0]["field_sources"])
        self.assertEqual(loaded[0]["tokenizer_compatibility"], "unknown")


if __name__ == "__main__":
    unittest.main()
