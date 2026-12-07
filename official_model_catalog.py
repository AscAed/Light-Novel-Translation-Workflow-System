"""Fetch and match public model documentation without provider credentials."""

from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from concurrent.futures import ThreadPoolExecutor

from utils import open_regular_file, write_text_atomically


_CACHE_VERSION = 1
_MAX_DOCUMENT_BYTES = 2 * 1024 * 1024
_MAX_CACHE_BYTES = 128 * 1024 * 1024
_MAX_DOCUMENTS = 320
_MAX_ROUTE_SCAN_ROUTES = 64
_FULL_CATALOG_FETCH_WORKERS = 3
_FULL_CATALOG_FETCH_BATCH_SIZE = 12
_FETCH_ATTEMPTS = 3
_RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}
_RETRY_DELAY_SECONDS = 0.2
_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}\Z")
_TOKEN_QUANTITY = re.compile(r"([\d,.]+)\s*([KMB])?\s*(tokens?)?", re.IGNORECASE)
_SOURCE_CONFIG = {
    "openai": {
        "name": "OpenAI",
        "host": "developers.openai.com",
        "index_url": "https://developers.openai.com/api/docs/models/all.md",
        "pricing_url": "https://developers.openai.com/api/docs/pricing.md",
    },
    "anthropic": {
        "name": "Anthropic",
        "host": "platform.claude.com",
        "index_url": "https://platform.claude.com/docs/en/models/overview.md",
        "pricing_url": "https://platform.claude.com/docs/en/about-claude/pricing.md",
    },
    "google": {
        "name": "Google Gemini",
        "host": "aistudio.google.com",
        "hosts": {"aistudio.google.com", "ai.google.dev", "deepmind.google"},
        "index_url": "https://aistudio.google.com/docs/models.md",
        "pricing_url": "https://ai.google.dev/gemini-api/docs/pricing.md",
    },
    "alibaba": {
        "name": "Alibaba Model Studio",
        "host": "help.aliyun.com",
        "index_url": (
            "https://help.aliyun.com/zh/model-studio/model-list-text-generation"
        ),
        "pricing_url": "https://help.aliyun.com/zh/model-studio/model-pricing",
    },
    "zhipu": {
        "name": "Zhipu GLM",
        "host": "docs.bigmodel.cn",
        "index_url": "https://docs.bigmodel.cn/llms.txt",
        "pricing_url": "https://docs.bigmodel.cn/cn/guide/start/pricing.md",
    },
    "deepseek": {
        "name": "DeepSeek",
        "host": "api-docs.deepseek.com",
        "index_url": "https://api-docs.deepseek.com/quick_start/pricing.md",
        "pricing_url": None,
    },
    "xai": {
        "name": "xAI",
        "host": "docs.x.ai",
        "hosts": {"docs.x.ai", "docs.grok.com"},
        "index_url": "https://docs.grok.com/developers/models",
        "pricing_url": None,
    },
    "mistral": {
        "name": "Mistral",
        "host": "docs.mistral.ai",
        "index_url": "https://docs.mistral.ai/models",
        "pricing_url": "https://docs.mistral.ai/inference/pricing",
        "capability_pages": {
            "codestral-embed": (
                "https://docs.mistral.ai/inference/embeddings/code-embeddings"
            ),
        },
    },
}
_GOOGLE_LINEAGE_REFERENCES = {
    "gemini-3.6-flash": {
        "model_id": "gemini-3.7-flash",
        "display_name": "Gemini 3.7 Flash",
        "url": "https://deepmind.google/models/model-cards/gemini-3-7-flash/",
    }
}
_PROVIDER_NAMESPACES = {
    "openai": {"openai"},
    "anthropic": {"anthropic"},
    "google": {"google", "gemini"},
    "alibaba": {"alibaba", "qwen", "tongyi"},
    "zhipu": {"glm", "zhipu"},
    "deepseek": {"deepseek"},
    "xai": {"xai"},
    "mistral": {"mistral"},
}
_FIELD_COVERAGE_STATUSES = {
    "parsed",
    "source-only",
    "not-published",
    "unknown",
}
_FIELD_COVERAGE_COMMON_FIELDS = (
    "identity",
    "display_name",
    "description",
    "aliases",
    "model_kind",
    "lifecycle",
    "context_window_tokens",
    "max_input_tokens",
    "max_output_tokens",
    "input_modalities",
    "output_modalities",
    "supported_endpoints",
    "supported_features",
    "pricing",
    "other_public_metadata",
    "tokenizer",
)
_FIELD_COVERAGE_EMBEDDING_FIELDS = (
    "output_dimension_min",
    "output_dimension_max",
    "output_dimension_recommended",
)
_FIELD_COVERAGE_TERMS = {
    "display_name": re.compile(
        r"\b(?:display name|model name)\b|模型名称|模型名",
        re.IGNORECASE,
    ),
    "description": re.compile(
        r"\b(?:description|overview)\b|简介|模型介绍|概述",
        re.IGNORECASE,
    ),
    "aliases": re.compile(r"\balias(?:es)?\b|别名", re.IGNORECASE),
    "lifecycle": re.compile(
        r"\b(?:active|preview|deprecated|retired|shutdown|lifecycle)\b|"
        r"已下线|下线|废弃|生命周期",
        re.IGNORECASE,
    ),
    "context_window_tokens": re.compile(
        r"\bcontext(?:\s+(?:window|length|limit))\b|上下文(?:窗口|长度|限制)",
        re.IGNORECASE,
    ),
    "max_input_tokens": re.compile(
        r"\b(?:maximum input|max(?:imum)? input|input token limit)\b|"
        r"最大输入|输入长度",
        re.IGNORECASE,
    ),
    "max_output_tokens": re.compile(
        r"\b(?:maximum output|max(?:imum)? output|output token limit)\b|"
        r"最大输出|输出长度",
        re.IGNORECASE,
    ),
    "input_modalities": re.compile(
        r"\b(?:input modalities|supported inputs|inputs\s*:)|输入模态",
        re.IGNORECASE,
    ),
    "output_modalities": re.compile(
        r"\b(?:output modalities|supported outputs|outputs\s*:)|输出模态",
        re.IGNORECASE,
    ),
    "supported_endpoints": re.compile(
        r"\b(?:supported endpoints|endpoints\s*:|endpoint support)\b|"
        r"API 接入|支持的接口|端点",
        re.IGNORECASE,
    ),
    "supported_features": re.compile(
        r"\b(?:supported features|capabilities|function calling|batch api)\b|"
        r"模型能力|功能",
        re.IGNORECASE,
    ),
    "output_dimension_min": re.compile(
        r"\b(?:minimum|min(?:imum)? dimension|dimension range)\b", re.IGNORECASE
    ),
    "output_dimension_max": re.compile(
        r"\b(?:maximum|max(?:imum)? dimension|dimension range|dimension size)\b",
        re.IGNORECASE,
    ),
    "output_dimension_recommended": re.compile(
        r"\b(?:recommended dimension|recommended dimensions|default dimension)\b",
        re.IGNORECASE,
    ),
}
_PRICE_SIGNAL = re.compile(
    r"(?:[$€¥]\s*\d|\b(?:USD|EUR|CNY)\s*\d|"
    r"\d+(?:\.\d+)?\s*(?:USD|EUR|CNY)\b|"
    r"\d+(?:\.\d+)?\s*元|人民币|/\s*(?:1m|million)\s*tokens)",
    re.IGNORECASE,
)


class OfficialModelCatalogError(ValueError):
    pass


class OfficialModelDetailNotFound(OfficialModelCatalogError):
    def __init__(self, provider, url, status_code):
        self.provider = provider
        self.url = url
        self.status_code = status_code
        super().__init__(
            f"Official model detail is unavailable (HTTP {status_code})."
        )


class OfficialModelDetailRedirectBlocked(OfficialModelCatalogError):
    def __init__(self, provider, url):
        self.provider = provider
        self.url = url
        super().__init__(
            f"{_SOURCE_CONFIG[provider]['name']} model detail redirected "
            "outside approved hosts."
        )


class _OfficialRedirectError(URLError):
    pass


def catalog_cache_path(profile_path):
    profile = Path(profile_path)
    return profile.with_name("official-model-catalog.json")


def _capability_url(provider, model):
    source = _SOURCE_CONFIG.get(provider, {})
    identities = {model.get("model_id"), *model.get("aliases", [])}
    for model_id, url in source.get("capability_pages", {}).items():
        if model_id in identities:
            return url
    return None


def catalog_field_coverage_fields(model_kind):
    if model_kind not in {"generation", "decision", "embedding", "unsupported"}:
        raise OfficialModelCatalogError("Public model kind is invalid.")
    fields = list(_FIELD_COVERAGE_COMMON_FIELDS)
    if model_kind == "embedding":
        fields.extend(_FIELD_COVERAGE_EMBEDDING_FIELDS)
    return tuple(fields)


def catalog_unknown_field_coverage(model_kind):
    return {
        "version": 1,
        "fields": {
            field: {"status": "unknown", "source_sha256": []}
            for field in catalog_field_coverage_fields(model_kind)
        },
    }


def _coverage_has_value(model, field):
    if field == "identity":
        return model.get("identity_verified") is True
    if field == "model_kind":
        return model.get("model_kind") in {
            "generation",
            "decision",
            "embedding",
            "unsupported",
        }
    if field == "lifecycle":
        return model.get("lifecycle") in {
            "active",
            "deprecated",
            "preview",
            "shutdown",
        }
    if field in {"other_public_metadata", "tokenizer"}:
        return False
    if field == "pricing":
        return bool(model.get("pricing"))
    value = model.get(field)
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value)
    return isinstance(value, int) and not isinstance(value, bool)


def _coverage_source_hashes(documents):
    hashes = []
    seen = set()
    for document in documents:
        value = document.get("sha256")
        if isinstance(value, str) and value not in seen:
            seen.add(value)
            hashes.append(value)
    return hashes


def build_catalog_field_coverage(model, documents, *, pricing_document=None):
    """Classify known public fields and retain source hashes for each claim."""
    if not isinstance(model, dict) or not isinstance(documents, list):
        raise OfficialModelCatalogError("Public field coverage input is invalid.")
    model_kind = model.get("model_kind")
    result = catalog_unknown_field_coverage(model_kind)
    identities = [
        value
        for value in (
            model.get("model_id"),
            model.get("display_name"),
            *model.get("aliases", []),
        )
        if isinstance(value, str) and value.strip()
    ]
    identity_text = [value.casefold() for value in identities]
    lineage_reference = _GOOGLE_LINEAGE_REFERENCES.get(model.get("model_id"))
    lineage_url = (
        lineage_reference.get("url")
        if isinstance(lineage_reference, dict)
        else None
    )
    related_model_reference = model.get("related_model_reference")
    lineage_document = next(
        (
            document
            for document in documents
            if lineage_url
            and document.get("url") == lineage_url
            and isinstance(related_model_reference, dict)
            and related_model_reference.get("url") == lineage_url
        ),
        None,
    )
    model_documents = [
        document
        for document in documents
        if document.get("url") != lineage_url
    ]
    core_documents = [
        document
        for document in model_documents
        if document.get("kind") in {"index", "detail", "model_card"}
    ]
    detail_documents = [
        document
        for document in model_documents
        if document.get("kind") in {"detail", "model_card"}
    ]
    capability_documents = [
        document
        for document in model_documents
        if document.get("kind") == "capability"
    ]
    model_scoped_documents = detail_documents + capability_documents
    price_documents = []
    for document in model_documents:
        if document.get("kind") not in {
            "index",
            "pricing",
            "detail",
            "model_card",
        }:
            continue
        content = document.get("content", "")
        folded = content.casefold()
        if (
            any(identity in folded for identity in identity_text)
            and _PRICE_SIGNAL.search(content)
        ):
            price_documents.append(document)

    for field, entry in result["fields"].items():
        evidence_documents = []
        status = "unknown"
        if field == "tokenizer":
            pass
        elif field == "pricing":
            if _coverage_has_value(model, field):
                status = "parsed"
                if pricing_document is not None:
                    evidence_documents = [
                        document
                        for document in documents
                        if document.get("sha256") == pricing_document.get("sha256")
                    ]
                else:
                    evidence_documents = [
                        document
                        for document in documents
                        if document.get("kind") == "pricing"
                    ]
                if not evidence_documents:
                    status = "unknown"
            elif price_documents:
                status = "source-only"
                evidence_documents = price_documents
        elif field == "other_public_metadata":
            if detail_documents:
                status = "source-only"
                evidence_documents = detail_documents
        elif (
            field == "output_dimension_recommended"
            and model.get("capability_status") == "conflicting_default"
            and capability_documents
        ):
            status = "source-only"
            evidence_documents = capability_documents
        elif _coverage_has_value(model, field):
            status = "parsed"
            field_document = model.get("field_source_documents", {}).get(field)
            if isinstance(field_document, dict):
                evidence_documents = [field_document]
            elif field == "description" and lineage_document is not None:
                evidence_documents = [*core_documents, lineage_document]
            elif field.startswith("output_dimension_") and capability_documents:
                evidence_documents = capability_documents
            else:
                evidence_documents = core_documents
        else:
            terms = _FIELD_COVERAGE_TERMS.get(field)
            if terms is not None:
                evidence_documents = [
                    document
                    for document in model_scoped_documents
                    if terms.search(document.get("content", ""))
                ]
                if evidence_documents:
                    status = "source-only"
        entry["status"] = status
        entry["source_sha256"] = _coverage_source_hashes(evidence_documents)
    return result


def catalog_field_coverage_summary(model):
    coverage = model.get("field_coverage", {})
    fields = coverage.get("fields", {}) if isinstance(coverage, dict) else {}
    grouped = {status: [] for status in _FIELD_COVERAGE_STATUSES}
    for field, entry in fields.items():
        if isinstance(entry, dict) and entry.get("status") in grouped:
            grouped[entry["status"]].append(field)
    return grouped


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _checked_at(timestamp):
    try:
        return datetime.fromisoformat(timestamp).date().isoformat()
    except (TypeError, ValueError) as exc:
        raise OfficialModelCatalogError("Catalog fetch timestamp is invalid.") from exc


def _allowed_url(provider, url):
    source = _SOURCE_CONFIG.get(provider)
    if source is None:
        return False
    try:
        parsed = urlsplit(url)
        hosts = source.get("hosts", {source["host"]})
        return (
            parsed.scheme == "https"
            and parsed.hostname in hosts
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
        )
    except (TypeError, ValueError):
        return False


class _OfficialRedirectHandler(HTTPRedirectHandler):
    def __init__(self, hostnames):
        super().__init__()
        self.hostnames = (
            {hostnames} if isinstance(hostnames, str) else set(hostnames)
        )

    def redirect_request(self, request, file_pointer, code, message, headers, url):
        try:
            parsed = urlsplit(url)
        except ValueError as exc:
            raise URLError("Official documentation redirected to an invalid URL.") from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in self.hostnames
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise _OfficialRedirectError(
                "Official documentation redirected outside its source host."
            )
        return super().redirect_request(
            request, file_pointer, code, message, headers, url
        )


class _MistralPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.model_links = []
        self.code_ids = []
        self.text = []
        self.title = ""
        self.description = ""
        self._anchor = None
        self._heading = False
        self._heading_text = []
        self._ignored_depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "style"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag == "meta":
            if attributes.get("property") == "og:title":
                self.title = attributes.get("content", "")
            elif attributes.get("name") == "description":
                self.description = attributes.get("content", "")
        if attributes.get("data-code-inline") == "true":
            self.code_ids.append(attributes.get("copy", ""))
        if tag == "a":
            self._anchor = [attributes.get("href", ""), []]
        elif tag == "h1":
            self._heading = True
            self._heading_text = []

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if tag == "a" and self._anchor is not None:
            self.model_links.append(
                (self._anchor[0], " ".join(self._anchor[1]))
            )
            self._anchor = None
        elif tag == "h1":
            if not self.title:
                self.title = " ".join(self._heading_text)
            self._heading = False

    def handle_data(self, data):
        if self._ignored_depth:
            return
        value = data.strip()
        if not value:
            return
        self.text.append(value)
        if self._anchor is not None:
            self._anchor[1].append(value)
        if self._heading:
            self._heading_text.append(value)


class _PricingTableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._table_depth = 0
        self._table = None
        self._row = None
        self._cell = None
        self._heading_tag = None
        self._heading_parts = []
        self._heading = ""
        self._ignored_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag.startswith("h") and len(tag) == 2 and tag[1].isdigit():
            self._heading_tag = tag
            self._heading_parts = []
        if tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._table = {"heading": self._heading, "rows": []}
        elif self._table_depth == 1 and tag == "tr":
            self._row = []
        elif (
            self._table_depth == 1
            and self._row is not None
            and tag in {"td", "th"}
        ):
            self._cell = []
        elif self._cell is not None and tag in {"br", "p", "div"}:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if self._table_depth == 1 and tag in {"td", "th"} and self._cell is not None:
            self._row.append(_plain_text(" ".join(self._cell)))
            self._cell = None
        elif self._table_depth == 1 and tag == "tr" and self._row is not None:
            if self._row:
                self._table["rows"].append(self._row)
            self._row = None
        elif tag == "table" and self._table_depth:
            self._table_depth -= 1
            if self._table_depth == 0 and self._table is not None:
                self.tables.append(self._table)
                self._table = None
                self._row = None
                self._cell = None
        if tag == self._heading_tag:
            value = _plain_text(" ".join(self._heading_parts))
            if value:
                self._heading = value[:200]
            self._heading_tag = None
            self._heading_parts = []

    def handle_data(self, data):
        if self._ignored_depth:
            return
        value = data.strip()
        if not value:
            return
        if self._cell is not None:
            self._cell.append(value)
        if self._heading_tag is not None:
            self._heading_parts.append(value)


def fetch_public_markdown(
    provider,
    url,
    opener=None,
    *,
    allow_blocked_detail_redirect=False,
):
    """GET one fixed-host public text document without cookie or auth headers."""
    if not _allowed_url(provider, url):
        raise OfficialModelCatalogError("Public documentation URL is not approved.")
    if not isinstance(allow_blocked_detail_redirect, bool):
        raise OfficialModelCatalogError("Detail redirect policy is invalid.")
    source = _SOURCE_CONFIG[provider]
    request = Request(
        url,
        headers={
            "Accept": "text/markdown,text/plain;q=0.9,*/*;q=0.1",
            "User-Agent": "TranslatorAI-PublicModelCatalog/1.0",
        },
        method="GET",
    )
    approved_hosts = source.get("hosts", {source["host"]})
    client = opener or build_opener(_OfficialRedirectHandler(approved_hosts))
    body = None
    for attempt in range(1, _FETCH_ATTEMPTS + 1):
        try:
            response = client.open(request, timeout=20)
            with response:
                if not _allowed_url(provider, response.geturl()):
                    raise OfficialModelCatalogError(
                        "Public documentation response host is not approved."
                    )
                body = response.read(_MAX_DOCUMENT_BYTES + 1)
            break
        except OfficialModelCatalogError:
            raise
        except _OfficialRedirectError as exc:
            if allow_blocked_detail_redirect:
                raise OfficialModelDetailRedirectBlocked(
                    provider,
                    url,
                ) from exc
            raise OfficialModelCatalogError(
                f"{source['name']} public documentation redirected "
                "outside approved hosts."
            ) from exc
        except HTTPError as exc:
            status_code = exc.code
            retryable = status_code in _RETRYABLE_HTTP_STATUS
            exc.close()
            if status_code in {404, 410}:
                raise OfficialModelDetailNotFound(
                    provider,
                    url,
                    status_code,
                ) from exc
            if attempt >= _FETCH_ATTEMPTS or not retryable:
                raise OfficialModelCatalogError(
                    f"Could not fetch {source['name']} public documentation "
                    f"(HTTP {status_code})."
                ) from exc
        except (OSError, URLError, TimeoutError, IncompleteRead) as exc:
            if attempt >= _FETCH_ATTEMPTS:
                raise OfficialModelCatalogError(
                    f"Could not fetch {source['name']} public documentation "
                    f"({type(exc).__name__})."
                ) from exc
        time.sleep(_RETRY_DELAY_SECONDS * attempt)
    if len(body) > _MAX_DOCUMENT_BYTES:
        raise OfficialModelCatalogError("Public documentation page exceeds its size limit.")
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise OfficialModelCatalogError(
            "Public documentation page is not valid UTF-8."
        ) from exc


def _document(provider, kind, url, content, fetched_at):
    raw = content.encode("utf-8")
    if len(raw) > _MAX_DOCUMENT_BYTES:
        raise OfficialModelCatalogError("Public documentation page exceeds its size limit.")
    if not _allowed_url(provider, url):
        raise OfficialModelCatalogError("Public documentation URL is not approved.")
    return {
        "provider": provider,
        "kind": kind,
        "url": url,
        "fetched_at": fetched_at,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "content": content,
    }


def _split_table_row(line):
    if not line.lstrip().startswith("|"):
        return []
    cells = line.strip().strip("|").split("|")
    return [cell.strip() for cell in cells]


def _plain_text(value):
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"`([^`]+)`", r"\1", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"\1", value)
    value = re.sub(r"\s+", " ", value)
    value = "".join(
        character
        for character in value
        if unicodedata.category(character)[0] != "C"
    )
    return value.strip(" *\t\r\n")


def _parse_openai_pricing(model_id, document):
    lines = document["content"].splitlines()
    tables = []
    schedule = "Pricing"
    index = 0
    while index < len(lines):
        heading = re.match(r"^\s*#{2,4}\s+(.+?)\s*$", lines[index])
        if heading:
            schedule = _plain_text(heading.group(1))[:200] or "Pricing"
        if not lines[index].lstrip().startswith("|"):
            index += 1
            continue
        table_lines = []
        while index < len(lines) and lines[index].lstrip().startswith("|"):
            table_lines.append(lines[index])
            index += 1
        if len(table_lines) < 3:
            continue
        columns = [_plain_text(cell) for cell in _split_table_row(table_lines[0])]
        separator = _split_table_row(table_lines[1])
        if (
            not columns
            or columns[0].casefold() != "model"
            or len(separator) != len(columns)
            or not all(
                re.fullmatch(r":?-+:?", cell.replace(" ", ""))
                for cell in separator
            )
        ):
            continue
        matching_rows = []
        malformed_match = False
        for line in table_lines[2:]:
            values = [_plain_text(cell) for cell in _split_table_row(line)]
            if not values or values[0] != model_id:
                continue
            if len(values) != len(columns) or not _PRICE_SIGNAL.search(" ".join(values[1:])):
                malformed_match = True
                continue
            matching_rows.append(values)
        if matching_rows and not malformed_match:
            tables.append(
                {
                    "schedule": schedule,
                    "columns": columns,
                    "rows": matching_rows,
                }
            )
        elif malformed_match:
            return []
    return tables


def _google_pricing_table(table_text, schedule):
    rows = []
    current = []
    for line in table_text.splitlines():
        stripped = line.strip()
        if stripped == "---":
            if current:
                rows.append(current)
                current = []
            continue
        cell = re.match(r"^\s*\*\s+(.*)$", line)
        if cell:
            current.append(cell.group(1).strip())
        elif current and stripped and not stripped.startswith("{%"):
            current[-1] += " " + stripped
    if current:
        rows.append(current)
    if len(rows) < 2:
        return None
    columns = [_plain_text(value) for value in rows[0]]
    if (
        len(columns) != 3
        or columns[0].casefold() != "feature"
        or columns[1].casefold() != "free tier"
        or not columns[2].casefold().startswith("paid tier")
        or any(len(row) != len(columns) for row in rows[1:])
        or not any(
            _PRICE_SIGNAL.search(" ".join(row))
            for row in rows[1:]
        )
    ):
        return None
    return {
        "schedule": schedule,
        "columns": columns,
        "rows": [[_plain_text(value) for value in row] for row in rows[1:]],
    }


def _parse_google_pricing(model_id, document):
    if document is None:
        return []
    text = document["content"]
    headings = list(re.finditer(r"(?m)^##\s+.+$", text))
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        section = text[heading.start():end]
        if not re.search(rf"`{re.escape(model_id)}`", section):
            continue
        tables = []
        tabs = list(
            re.finditer(
                r'{%\s*tab\s+title="([^"]+)"\s*%}(.*?){%\s*/tab\s*%}',
                section,
                re.DOTALL,
            )
        )
        scopes = [
            (match.group(1), match.group(2))
            for match in tabs
        ] or [("Default", section)]
        for schedule, scope in scopes:
            for table in re.finditer(
                r"{%\s*table\s*%}(.*?){%\s*/table\s*%}",
                scope,
                re.DOTALL,
            ):
                parsed = _google_pricing_table(table.group(1), schedule)
                if parsed is not None:
                    tables.append(parsed)
        return tables
    return []


def _pricing_model_id_matches(model, value):
    plain = _plain_text(value)
    identities = [
        item
        for item in (
            model.get("model_id"),
            *model.get("aliases", []),
            model.get("display_name"),
        )
        if isinstance(item, str)
        and item.strip()
        and (
            item == model.get("display_name")
            or _MODEL_ID.fullmatch(item)
        )
    ]
    folded = plain.casefold()
    if folded in {item.casefold() for item in identities}:
        return True
    if any(
        folded.startswith(identity.casefold())
        and re.fullmatch(
            r"\s*\([^()\r\n]{1,160}\)",
            plain[len(identity):],
        )
        for identity in identities
    ):
        return True
    match = re.match(r"([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})(?:\s|$)", plain)
    return bool(
        match
        and match.group(1).casefold()
        in {
            item.casefold()
            for item in (model.get("model_id"), *model.get("aliases", []))
            if isinstance(item, str)
        }
    )


def _is_price_column(column):
    return bool(
        re.search(
            r"price|pricing|cost|单价|价格|收费",
            column,
            re.IGNORECASE,
        )
    )


def _is_token_cost_column(column):
    return bool(
        re.search(
            r"\b(?:input|output|cached|cache hit|cache write|cache creation)\b",
            column,
            re.IGNORECASE,
        )
    )


def _has_pricing_columns(columns):
    return any(
        _is_price_column(column) or _is_token_cost_column(column)
        for column in columns
    )


def _has_public_price(columns, row):
    price_indexes = [
        index
        for index, column in enumerate(columns)
        if _is_price_column(column)
    ]
    if not price_indexes:
        return any(
            _PRICE_SIGNAL.search(row[index])
            for index, column in enumerate(columns)
            if _is_token_cost_column(column)
        )
    values = " ".join(row[index] for index in price_indexes)
    if _PRICE_SIGNAL.search(values):
        return True
    unit_in_header = any(
        re.search(
            r"(?:元|人民币|CNY|USD|EUR|美元|¥).*(?:token|百万|1m|million)|"
            r"(?:token|百万|1m|million).*(?:元|人民币|CNY|USD|EUR|美元|¥)",
            columns[index],
            re.IGNORECASE,
        )
        for index in price_indexes
    )
    return unit_in_header and any(
        re.fullmatch(
            r"(?:\d+(?:\.\d+)?|免费|限时免费|无|N/?A|not applicable)",
            row[index],
            re.IGNORECASE,
        )
        for index in price_indexes
    )


def _model_rows_table(model, schedule, columns, candidate_rows):
    matching_rows = []
    for values in candidate_rows:
        if not values or not _pricing_model_id_matches(model, values[0]):
            continue
        if (
            len(values) != len(columns)
            or not _has_public_price(columns, values)
        ):
            return None, True
        matching_rows.append(values)
    if not matching_rows:
        return None, False
    return {
        "schedule": schedule[:200] or "Pricing",
        "columns": columns,
        "rows": matching_rows,
    }, False


def _parse_markdown_provider_pricing(model, document):
    lines = document["content"].splitlines()
    tables = []
    schedule = "Pricing"
    seen = set()
    index = 0
    while index < len(lines):
        heading = re.match(r"^\s*#{2,4}\s+(.+?)\s*$", lines[index])
        if heading:
            schedule = _plain_text(heading.group(1))[:200] or "Pricing"
        if not lines[index].lstrip().startswith("|"):
            index += 1
            continue
        table_lines = []
        while index < len(lines) and lines[index].lstrip().startswith("|"):
            table_lines.append(lines[index])
            index += 1
        if len(table_lines) < 3:
            continue
        columns = [_plain_text(cell) for cell in _split_table_row(table_lines[0])]
        separator = _split_table_row(table_lines[1])
        if (
            not columns
            or not re.search(r"model|模型", columns[0], re.IGNORECASE)
            or not _has_pricing_columns(columns)
            or len(separator) != len(columns)
            or not all(
                re.fullmatch(r":?-+:?", cell.replace(" ", ""))
                for cell in separator
            )
        ):
            continue
        table, malformed = _model_rows_table(
            model,
            schedule,
            columns,
            [
                [_plain_text(cell) for cell in _split_table_row(line)]
                for line in table_lines[2:]
            ],
        )
        if malformed:
            return []
        if table is not None:
            key = (
                table["schedule"],
                tuple(table["columns"]),
                tuple(tuple(row) for row in table["rows"]),
            )
            if key not in seen:
                seen.add(key)
                tables.append(table)
    return tables


def _parse_alibaba_pricing(model, document):
    page = _PricingTableParser()
    page.feed(document["content"])
    tables = []
    seen = set()
    for index, source_table in enumerate(page.tables, start=1):
        rows = source_table["rows"]
        if len(rows) < 2 or not rows[0]:
            continue
        columns = [_plain_text(cell) for cell in rows[0]]
        if not re.search(r"model|模型", columns[0], re.IGNORECASE):
            continue
        table, malformed = _model_rows_table(
            model,
            source_table["heading"] or f"Alibaba pricing table {index}",
            columns,
            [[_plain_text(cell) for cell in row] for row in rows[1:]],
        )
        if malformed:
            return []
        if table is not None:
            key = (
                tuple(table["columns"]),
                tuple(tuple(row) for row in table["rows"]),
            )
            if key not in seen:
                seen.add(key)
                tables.append(table)
    return tables


def _parse_deepseek_pricing(model, document):
    table_lines = []
    in_table = False
    for line in document["content"].splitlines():
        if line.lstrip().startswith("|"):
            in_table = True
            table_lines.append(line)
        elif in_table:
            break
    if len(table_lines) < 3:
        return []
    columns = [_plain_text(value) for value in _split_table_row(table_lines[0])]
    identities = {
        value.casefold()
        for value in (model.get("model_id"), *model.get("aliases", []))
        if isinstance(value, str)
    }
    identity_columns = []
    for index, value in enumerate(columns):
        match = re.fullmatch(
            r"(deepseek-[A-Za-z0-9._-]+)(?:\(\d+\))?",
            value,
            re.IGNORECASE,
        )
        if match and match.group(1).casefold() in identities:
            identity_columns.append(index)
    if len(identity_columns) != 1:
        return []

    model_column = identity_columns[0]
    rows = []
    for line in table_lines[2:]:
        values = [_plain_text(value) for value in _split_table_row(line)]
        if len(values) != len(columns):
            return []
        label = values[0]
        if not re.match(r"(?i)^pricing(?:\b|\s*\()", label):
            continue
        charge = values[1] if len(values) > 1 else ""
        schedule = values[2] if len(values) > 2 else ""
        price = values[model_column]
        if (
            not re.search(r"(?i)input|output|token", charge)
            or not re.search(r"(?i)off[\s-]?peak|peak|standard", schedule)
            or not _PRICE_SIGNAL.search(price)
        ):
            continue
        rows.append([charge, schedule, price])
    if not rows:
        return []
    return [
        {
            "schedule": "Model prices (per 1M tokens)",
            "columns": ["Charge", "Schedule", "Price"],
            "rows": rows,
        }
    ]


def _parse_xai_pricing(model, document):
    section = re.search(
        r"(?ims)^###\s+Text API Pricing\s*\n(.*?)(?=^###?\s+|\Z)",
        document["content"],
    )
    if not section:
        return []
    return _parse_markdown_provider_pricing(
        model,
        {**document, "content": section.group(1)},
    )


def _parse_mistral_pricing(model, document):
    page = _PricingTableParser()
    try:
        page.feed(document["content"])
        page.close()
    except (AssertionError, ValueError):
        return []
    tables = []
    seen = set()
    for index, source_table in enumerate(page.tables, start=1):
        rows = source_table["rows"]
        if len(rows) < 2 or not rows[0]:
            continue
        columns = [_plain_text(cell) for cell in rows[0]]
        if (
            not re.search(r"model", columns[0], re.IGNORECASE)
            or not _has_pricing_columns(columns)
        ):
            continue
        table, malformed = _model_rows_table(
            model,
            source_table["heading"] or f"Mistral pricing table {index}",
            columns,
            [[_plain_text(cell) for cell in row] for row in rows[1:]],
        )
        if malformed:
            return []
        if table is not None:
            key = (
                table["schedule"],
                tuple(table["columns"]),
                tuple(tuple(row) for row in table["rows"]),
            )
            if key not in seen:
                seen.add(key)
                tables.append(table)
    return tables


def _parse_model_pricing(model, document):
    if document is None:
        return []
    if model["provider"] == "openai":
        return _parse_openai_pricing(model["model_id"], document)
    if model["provider"] == "anthropic":
        return _parse_markdown_provider_pricing(model, document)
    if model["provider"] == "google":
        return _parse_google_pricing(model["model_id"], document)
    if model["provider"] == "alibaba":
        return _parse_alibaba_pricing(model, document)
    if model["provider"] == "zhipu":
        return _parse_markdown_provider_pricing(model, document)
    if model["provider"] == "deepseek":
        return _parse_deepseek_pricing(model, document)
    if model["provider"] == "xai":
        return _parse_xai_pricing(model, document)
    if model["provider"] == "mistral":
        return _parse_mistral_pricing(model, document)
    return []


def _parse_token_quantity(value):
    match = _TOKEN_QUANTITY.fullmatch(_plain_text(value))
    if not match:
        return None
    number = float(match.group(1).replace(",", ""))
    scale = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
    result = int(number * scale.get((match.group(2) or "").upper(), 1))
    return result if 0 <= result <= 1_000_000_000 else None


def _empty_model(provider, model_id, display_name, description, docs_url, checked_at):
    if not isinstance(model_id, str) or not _MODEL_ID.fullmatch(model_id):
        raise OfficialModelCatalogError("Official documentation has an invalid model ID.")
    return {
        "provider": provider,
        "model_id": model_id,
        "display_name": _plain_text(display_name)[:200],
        "description": _plain_text(description)[:1000],
        "docs_url": docs_url,
        "checked_at": checked_at,
        "identity_verified": False,
        "aliases": [],
        "lifecycle": "unknown",
        "model_kind": "generation",
        "context_window_tokens": None,
        "max_input_tokens": None,
        "max_output_tokens": None,
        "input_modalities": [],
        "output_modalities": [],
        "supported_endpoints": [],
        "supported_features": [],
        "output_dimension_min": None,
        "output_dimension_max": None,
        "output_dimension_recommended": [],
        "pricing": [],
    }


def _parse_openai_index(document):
    models = {}
    section = ""
    pattern = re.compile(
        r"^-\s+\[([^\]]+)\]\((/api/docs/models/[A-Za-z0-9._-]+\.md)\):\s*(.*)$"
    )
    for line in document["content"].splitlines():
        heading = re.match(r"^##\s+(.+)$", line)
        if heading:
            section = heading.group(1).lower()
        match = pattern.match(line.strip())
        if not match:
            continue
        name, path, description = match.groups()
        slug = Path(path).stem
        url = urljoin("https://developers.openai.com", path)
        if not _allowed_url("openai", url):
            continue
        model = _empty_model(
            "openai", slug, name, description, url, _checked_at(document["fetched_at"])
        )
        model["identity_verified"] = False
        model["lifecycle"] = "active"
        if "deprecated" in section or "deprecated" in description.lower():
            model["lifecycle"] = "deprecated"
        elif "shut down" in description.lower() or "shutdown" in description.lower():
            model["lifecycle"] = "shutdown"
        previous = models.get(slug)
        if previous is None or (
            previous["lifecycle"] == "deprecated"
            and model["lifecycle"] == "active"
        ):
            models[slug] = model
    return list(models.values())


def _parse_google_index(document):
    text = document["content"]
    checked_at = _checked_at(document["fetched_at"])
    links = list(
        re.finditer(
            r"\*\s+\[([^\]]+)\]\((/docs/models/[A-Za-z0-9._-]+)\)",
            text,
        )
    )
    models = {}
    for index, link in enumerate(links):
        next_start = links[index + 1].start() if index + 1 < len(links) else len(text)
        block = text[link.end():next_start]
        model_match = re.search(r"\*\s+`([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})`", block)
        if not model_match:
            continue
        model_id = model_match.group(1)
        detail_url = urljoin("https://aistudio.google.com", link.group(2) + ".md")
        if not _allowed_url("google", detail_url):
            continue
        description = re.sub(r"\s+", " ", block[:model_match.start()])
        model = _empty_model(
            "google",
            model_id,
            link.group(1),
            description,
            detail_url,
            checked_at,
        )
        model["identity_verified"] = True
        model["lifecycle"] = "active"
        lower = block.lower()
        if "deprecated" in lower or "no longer available" in lower:
            model["lifecycle"] = "deprecated"
        if model_id.startswith("gemini-embedding-"):
            model["model_kind"] = "embedding"
        elif "decision" in model_id:
            model["model_kind"] = "decision"
        models[model_id] = model
    return list(models.values())


def _parse_anthropic_index(document):
    lines = document["content"].splitlines()
    table_lines = []
    in_table = False
    for line in lines:
        if line.lstrip().startswith("|"):
            in_table = True
            table_lines.append(line)
        elif in_table:
            break
    if len(table_lines) < 3:
        raise OfficialModelCatalogError("Anthropic model table was not recognized.")
    header = _split_table_row(table_lines[0])
    if not header or header[0].lower() != "feature":
        raise OfficialModelCatalogError("Anthropic model table columns changed.")
    columns = header[1:]
    rows = {}
    for line in table_lines[2:]:
        cells = _split_table_row(line)
        if len(cells) == len(columns) + 1:
            rows[_plain_text(cells[0]).lower()] = cells[1:]
    ids = rows.get("claude api id")
    if not ids:
        raise OfficialModelCatalogError("Anthropic public model IDs were not found.")
    page_urls = rows.get("model page", [""] * len(columns))
    descriptions = rows.get("description", [""] * len(columns))
    context_values = rows.get("context window", [""] * len(columns))
    output_values = rows.get("max output", [""] * len(columns))
    aliases = rows.get("claude api alias", [""] * len(columns))
    checked_at = _checked_at(document["fetched_at"])
    models = []
    for index, model_id_cell in enumerate(ids):
        model_id_match = re.search(r"`([^`]+)`", model_id_cell)
        if not model_id_match:
            continue
        model_id = model_id_match.group(1)
        if not _MODEL_ID.fullmatch(model_id):
            continue
        page_match = re.search(
            r"\]\((https://platform\.claude\.com/[^)]+)\)",
            page_urls[index],
        )
        docs_url = page_match.group(1) + ".md" if page_match else document["url"]
        if not _allowed_url("anthropic", docs_url):
            docs_url = document["url"]
        model = _empty_model(
            "anthropic",
            model_id,
            columns[index],
            descriptions[index] if index < len(descriptions) else "",
            docs_url,
            checked_at,
        )
        model["identity_verified"] = True
        model["context_window_tokens"] = _parse_token_quantity(
            context_values[index] if index < len(context_values) else ""
        )
        model["max_output_tokens"] = _parse_token_quantity(
            output_values[index] if index < len(output_values) else ""
        )
        if index < len(aliases):
            alias_match = re.search(r"`([^`]+)`", aliases[index])
            if alias_match and alias_match.group(1) != model_id:
                model["aliases"] = [alias_match.group(1)]
        if page_match:
            model["details_url"] = page_match.group(1) + ".md"
        models.append(model)
    if not models:
        raise OfficialModelCatalogError("Anthropic public model table has no IDs.")
    return models


def _parse_deepseek_index(document):
    table_lines = []
    in_table = False
    for line in document["content"].splitlines():
        if line.lstrip().startswith("|"):
            in_table = True
            table_lines.append(line)
        elif in_table:
            break
    if len(table_lines) < 3:
        raise OfficialModelCatalogError("DeepSeek public model table was not recognized.")

    header = _split_table_row(table_lines[0])
    model_columns = []
    for index, cell in enumerate(header):
        match = re.fullmatch(
            r"(deepseek-[A-Za-z0-9._-]+)(?:\((\d+)\))?",
            _plain_text(cell),
            re.IGNORECASE,
        )
        if match:
            model_id = match.group(1)
            if not _MODEL_ID.fullmatch(model_id):
                raise OfficialModelCatalogError("DeepSeek public model ID is invalid.")
            model_columns.append((index, model_id))
    if not model_columns or len({model_id for _, model_id in model_columns}) != len(
        model_columns
    ):
        raise OfficialModelCatalogError("DeepSeek public model IDs were not found.")

    rows = []
    for line in table_lines[2:]:
        cells = _split_table_row(line)
        if len(cells) != len(header):
            raise OfficialModelCatalogError(
                "DeepSeek public model table columns changed."
            )
        if all(re.fullmatch(r":?-+:?", cell.replace(" ", "")) for cell in cells):
            continue
        rows.append(cells)

    checked_at = _checked_at(document["fetched_at"])
    models = {}
    for column, raw_id in model_columns:
        model_id = re.sub(r"\(\d+\)$", "", raw_id)
        if not _MODEL_ID.fullmatch(model_id):
            raise OfficialModelCatalogError("DeepSeek public model ID is invalid.")
        model = _empty_model(
            "deepseek",
            model_id,
            model_id,
            "DeepSeek model listed in its official public model and pricing table.",
            document["url"],
            checked_at,
        )
        model["identity_verified"] = True
        model["lifecycle"] = "active"
        model["input_modalities"] = ["text"]
        model["output_modalities"] = ["text"]
        model["_model_column"] = column
        model["_model_version"] = ""
        models[model_id] = model

    for row in rows:
        label = _plain_text(row[0]).casefold()
        for model_id, model in models.items():
            value = _plain_text(row[model["_model_column"]])
            if label == "model version":
                model["_model_version"] = value
            elif label == "context length":
                model["context_window_tokens"] = _parse_token_quantity(value)
            elif label == "max output":
                model["max_output_tokens"] = _parse_token_quantity(
                    re.sub(r"(?i)^maximum:\s*", "", value)
                )
            elif label == "features":
                feature = _plain_text(row[1])
                if not feature or not value:
                    continue
                if value == "✓":
                    model["supported_features"].append(feature)
                    if feature.casefold().endswith(" api"):
                        model["supported_endpoints"].append(feature)
                    if feature.casefold() == "vision":
                        model["input_modalities"].append("image")
                elif value.casefold() != "not supported":
                    model["supported_features"].append(f"{feature}: {value}")

    content = document["content"]
    legacy_aliases = re.search(
        r"(?i)legacy names\s+(.+?)\s+are still accepted",
        content,
    )
    if legacy_aliases:
        flash = models.get("deepseek-flash")
        if flash is not None:
            flash["aliases"] = [
                alias
                for alias in re.findall(r"`([^`]+)`", legacy_aliases.group(1))
                if alias != flash["model_id"] and _MODEL_ID.fullmatch(alias)
            ]

    for model in models.values():
        model["description"] = model.pop("_model_version") or model["description"]
        model.pop("_model_column")
        model["source_document_url"] = document["url"]
        model["source_document_fetched_at"] = document["fetched_at"]
        model["source_document_sha256"] = document["sha256"]
    if not models:
        raise OfficialModelCatalogError("DeepSeek public model table has no models.")
    return list(models.values())


def _mistral_identity_pattern(slug):
    detail_url = f"https://docs.mistral.ai/models/{slug}"
    return re.compile(
        r'\\\"modelIds\\\":(?P<model_ids>\[[^]]*\]),'
        r'\\\"aliases\\\":(?P<aliases>\[[^]]*\]),'
        r'\\\"documentationUrl\\\":\\\"'
        + re.escape(detail_url)
        + r'\\\"'
    )


def _mistral_identity(document_content, slug, *, allow_missing=False):
    pattern = _mistral_identity_pattern(slug)
    matches = list(pattern.finditer(document_content))
    if not matches:
        raise OfficialModelCatalogError(
            "Mistral model identity fields were not recognized."
        )

    identities = set()
    for match in matches:
        try:
            model_ids_text = json.loads('"' + match.group("model_ids") + '"')
            aliases_text = json.loads('"' + match.group("aliases") + '"')
            model_ids = json.loads(model_ids_text)
            aliases = json.loads(aliases_text)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise OfficialModelCatalogError(
                "Mistral model identity fields are invalid."
            ) from exc
        if not model_ids and allow_missing:
            return None, []
        if (
            not isinstance(model_ids, list)
            or not 1 <= len(model_ids) <= 32
            or not all(
                isinstance(model_id, str) and _MODEL_ID.fullmatch(model_id)
                for model_id in model_ids
            )
            or len(set(model_ids)) != len(model_ids)
            or not isinstance(aliases, list)
            or len(aliases) > 32
            or not all(
                isinstance(alias, str) and _MODEL_ID.fullmatch(alias)
                for alias in aliases
            )
        ):
            raise OfficialModelCatalogError(
                "Mistral model identity fields are invalid."
            )
        identities.add((tuple(model_ids), tuple(aliases)))
    if len(identities) != 1:
        raise OfficialModelCatalogError(
            "Mistral model identity fields conflict."
        )
    model_ids, documented_aliases = next(iter(identities))
    return model_ids[0], sorted(
        set((*model_ids[1:], *documented_aliases)) - {model_ids[0]}
    )


def _parse_mistral_html(content):
    if not isinstance(content, str) or "<html" not in content[:2048].casefold():
        raise OfficialModelCatalogError("Mistral public page is not HTML.")
    parser = _MistralPageParser()
    try:
        parser.feed(content)
        parser.close()
    except (AssertionError, ValueError) as exc:
        raise OfficialModelCatalogError(
            "Mistral public HTML could not be parsed."
        ) from exc
    return parser


def _parse_mistral_index(document):
    page = _parse_mistral_html(document["content"])
    checked_at = _checked_at(document["fetched_at"])
    models = {}
    for href, link_text in page.model_links:
        try:
            parsed = urlsplit(href)
        except ValueError:
            continue
        match = re.fullmatch(r"/models/([A-Za-z0-9][A-Za-z0-9._-]{0,255})", parsed.path)
        if (
            not match
            or parsed.scheme
            or parsed.netloc
            or parsed.query
            or parsed.fragment
        ):
            continue
        slug = match.group(1)
        if not _mistral_identity_pattern(slug).search(document["content"]):
            continue
        detail_url = f"https://docs.mistral.ai/models/{slug}"
        model_id, aliases = _mistral_identity(
            document["content"],
            slug,
            allow_missing=True,
        )
        if model_id is None:
            continue
        model = _empty_model(
            "mistral",
            model_id,
            link_text or slug,
            "",
            detail_url,
            checked_at,
        )
        model["identity_verified"] = True
        model["aliases"] = aliases
        model["lifecycle"] = "unknown"
        model["details_url"] = detail_url
        if re.search(r"\b(?:embedding|embed)\b", link_text, re.IGNORECASE):
            model["model_kind"] = "embedding"
        elif re.search(
            r"\b(?:ocr|moderation|transcription|speech)\b",
            link_text,
            re.IGNORECASE,
        ):
            model["model_kind"] = "unsupported"
        models.setdefault(model_id, model)
    if not models:
        raise OfficialModelCatalogError(
            "Mistral official model IDs were not found."
        )
    return list(models.values())


def _parse_mistral_detail(model, document):
    page = _parse_mistral_html(document["content"])
    slug = urlsplit(document["url"]).path.rsplit("/", 1)[-1]
    official_id, aliases = _mistral_identity(document["content"], slug)
    if model["model_id"] not in {official_id, *aliases}:
        raise OfficialModelCatalogError(
            "Mistral detail model ID does not match its public catalog entry."
        )
    model["model_id"] = official_id
    model["aliases"] = aliases
    model["identity_verified"] = True
    if page.title:
        model["display_name"] = _plain_text(
            re.sub(r"\s*\|\s*Mistral documentation\s*$", "", page.title)
        )[:200]
    if page.description:
        model["description"] = _plain_text(page.description)[:1000]

    for index, label in enumerate(page.text[:-1]):
        if label.casefold() == "context":
            context = _parse_token_quantity(page.text[index + 1])
            if context is not None:
                model["context_window_tokens"] = context
    if model["model_kind"] == "embedding":
        model["input_modalities"] = ["text"]
        model["output_modalities"] = ["embedding"]

    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_mistral_embedding_capability(model, document):
    page = _parse_mistral_html(document["content"])
    if (
        document["url"] != _capability_url("mistral", model)
        or model["model_kind"] != "embedding"
    ):
        raise OfficialModelCatalogError(
            "Mistral embedding capability source does not match the model."
        )
    text = "\n".join(page.text)
    if not re.search(r"\bCodestral Embed API\b", text, re.IGNORECASE):
        raise OfficialModelCatalogError(
            "Mistral embedding capability identity was not recognized."
        )
    identities = {model["model_id"], *model.get("aliases", [])}
    if not any(
        re.search(
            rf"(?<![A-Za-z0-9._:/-]){re.escape(model_id)}(?![A-Za-z0-9._:/-])",
            text,
            re.IGNORECASE,
        )
        for model_id in identities
    ):
        raise OfficialModelCatalogError(
            "Mistral embedding capability model ID was not recognized."
        )

    defaults = {
        int(value)
        for value in re.findall(
            r"\bdefaults?\s+(?:to|is)\s+(\d+)\b",
            text,
            re.IGNORECASE,
        )
    }
    maxima = {
        int(value)
        for value in re.findall(
            r"\bmaximum value of\s+(\d+)\b",
            text,
            re.IGNORECASE,
        )
    }
    if len(defaults) > 1 or len(maxima) != 1:
        raise OfficialModelCatalogError(
            "Mistral embedding dimensions were not recognized."
        )
    maximum_dimension = next(iter(maxima))
    if not 1 <= maximum_dimension <= 1_000_000:
        raise OfficialModelCatalogError(
            "Mistral embedding dimensions are invalid."
        )
    default_dimension = next(iter(defaults)) if defaults else None
    if default_dimension is not None and not 1 <= default_dimension <= maximum_dimension:
        raise OfficialModelCatalogError(
            "Mistral embedding dimensions are invalid."
        )
    sample_dimensions = {
        int(returned)
        for returned, described in re.findall(
            r"\breturns\s+(\d+)\s*,?\s*which means that our embedding "
            r"dimension is\s+(\d+)",
            text,
            re.IGNORECASE,
        )
        if returned == described
    }
    model["capability_status"] = (
        "conflicting_default"
        if default_dimension is not None
        and sample_dimensions
        and any(value != default_dimension for value in sample_dimensions)
        else "parsed"
        if default_dimension is not None
        else "partial"
    )
    model["output_dimension_min"] = None
    model["output_dimension_max"] = maximum_dimension
    return model


def _parse_xai_index(document):
    text = document["content"]
    section = re.search(
        r"(?ims)^###\s+Text API Pricing\s*\n(.*?)(?=^###?\s+|\Z)",
        text,
    )
    if not section:
        raise OfficialModelCatalogError("xAI text model pricing table was not found.")
    table_lines = [
        line for line in section.group(1).splitlines()
        if line.lstrip().startswith("|")
    ]
    if len(table_lines) < 3:
        raise OfficialModelCatalogError("xAI text model table was not recognized.")
    header = [_plain_text(cell).casefold() for cell in _split_table_row(table_lines[0])]
    if header[:2] != ["model", "context"] or not {
        "input / 1m tokens",
        "cached input / 1m tokens",
        "output / 1m tokens",
    }.issubset(header):
        raise OfficialModelCatalogError("xAI text model table columns changed.")
    separators = _split_table_row(table_lines[1])
    if len(separators) != len(header) or not all(
        re.fullmatch(r":?-+:?", cell.replace(" ", ""))
        for cell in separators
    ):
        raise OfficialModelCatalogError(
            "xAI text model table separator was not recognized."
        )

    checked_at = _checked_at(document["fetched_at"])
    models = {}
    for line in table_lines[2:]:
        cells = _split_table_row(line)
        if len(cells) != len(header):
            raise OfficialModelCatalogError("xAI text model table columns changed.")
        label = _plain_text(cells[0])
        match = re.fullmatch(
            r"([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})(?:\s*\([^)]*\))?",
            label,
        )
        if not match:
            raise OfficialModelCatalogError("xAI text model ID was not recognized.")
        model_id = match.group(1)
        if not _MODEL_ID.fullmatch(model_id):
            raise OfficialModelCatalogError("xAI public model ID is invalid.")
        context = _parse_token_quantity(cells[1])
        existing = models.get(model_id)
        if existing is not None:
            if (
                existing["context_window_tokens"] is not None
                and context is not None
                and existing["context_window_tokens"] != context
            ):
                raise OfficialModelCatalogError(
                    "xAI model context values conflict across pricing tiers."
                )
            continue

        detail_url = (
            f"https://docs.grok.com/developers/models/{model_id}.md"
        )
        model = _empty_model(
            "xai",
            model_id,
            model_id,
            "xAI model listed in its official Text API pricing table.",
            detail_url,
            checked_at,
        )
        model["context_window_tokens"] = context
        model["details_url"] = detail_url
        models[model_id] = model
    if not models:
        raise OfficialModelCatalogError("xAI public model table has no IDs.")
    return list(models.values())


def _parse_openai_detail(model, document):
    text = document["content"]
    official_id = re.search(r"(?m)^Model ID:\s*`([^`]+)`\s*$", text)
    if not official_id:
        raise OfficialModelCatalogError("OpenAI model detail has no declared Model ID.")
    model_id = official_id.group(1)
    if not _MODEL_ID.fullmatch(model_id):
        raise OfficialModelCatalogError("OpenAI model detail ID is invalid.")
    model["model_id"] = model_id
    model["identity_verified"] = True
    heading = re.search(r"(?m)^#\s+(.+)$", text)
    if heading:
        model["display_name"] = _plain_text(heading.group(1))[:200]
    for pattern, field in (
        (r"(?m)^-\s+([\d,]+)\s+context window\s*$", "context_window_tokens"),
        (r"(?m)^-\s+Maximum input tokens:\s*([\d,]+)\s*$", "max_input_tokens"),
        (r"(?m)^-\s+([\d,]+)\s+max output tokens\s*$", "max_output_tokens"),
    ):
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            model[field] = int(found.group(1).replace(",", ""))
    for label, field in (
        ("Input modalities", "input_modalities"),
        ("Output modalities", "output_modalities"),
    ):
        found = re.search(rf"(?m)^-\s+{label}:\s*(.+)$", text, re.IGNORECASE)
        if found:
            model[field] = [
                item.strip().lower()
                for item in found.group(1).split(",")
                if item.strip()
            ]
    endpoints_start = re.search(r"(?m)^## Endpoints\s*$", text)
    if endpoints_start:
        endpoints_text = text[endpoints_start.end():]
        endpoints_text = re.split(r"(?m)^## ", endpoints_text, maxsplit=1)[0]
        for line in endpoints_text.splitlines():
            cells = _split_table_row(line)
            if len(cells) >= 3 and _plain_text(cells[-1]).lower() == "supported":
                model["supported_endpoints"].append(_plain_text(cells[0]))
    features = re.search(
        r"(?ms)^## Supported features\s*\n(.*?)(?=^## |\Z)", text
    )
    if features:
        model["supported_features"] = [
            _plain_text(line.lstrip("- "))
            for line in features.group(1).splitlines()
            if line.startswith("- ")
        ]
    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_google_detail(model, document):
    text = document["content"]
    heading = re.search(r"(?m)^#\s+[^\n]+\s*$", text)
    if heading:
        intro = text[heading.end():]
        callout = re.search(
            r"\{% callout\b[^%]*%\}(.*?)\{% /callout %\}",
            intro,
            re.IGNORECASE | re.DOTALL,
        )
        descriptions = []
        if callout:
            note = re.sub(r"\{%[^%]*%\}", " ", callout.group(1))
            note = _plain_text(note)
            if note:
                descriptions.append(note)
            intro = intro[callout.end():]
        for paragraph in re.split(r"\n\s*\n", intro):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if paragraph.startswith("## "):
                break
            if re.search(r"\{% button\b", paragraph, re.IGNORECASE):
                break
            paragraph = re.sub(r"\{%[^%]*%\}", " ", paragraph)
            paragraph = _plain_text(paragraph)
            if paragraph:
                descriptions.append(paragraph)
                break
        stable_version = re.search(
            r"(?im)^\s*\*\s*Stable:\s*`([^`]+)`\s*$",
            text,
        )
        latest_update = re.search(
            r'(?is)\{% icon name="calendar_month" /%\}\s*Latest update'
            r".{0,400}?\n\s*\*\s*([A-Za-z]+\s+\d{4})\b",
            text,
        )
        model_card = re.search(
            r"(?im)^\s*\*\s*\[Model card\]\((https://[^)]+)\)",
            text,
        )
        if model_card and _allowed_url("google", model_card.group(1)):
            model["model_card_url"] = model_card.group(1)
        version_details = []
        if stable_version:
            version_details.append(f"Stable version: {stable_version.group(1)}.")
        if latest_update:
            version_details.append(f"Latest update: {latest_update.group(1)}.")
        if model_card:
            version_details.append(f"Model card: {model_card.group(1)}.")
        if version_details:
            descriptions.extend(version_details)
        if descriptions:
            model["description"] = " ".join(descriptions)[:1000]
    code = re.search(
        r"(?is)Model code.{0,500}?`([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})`",
        text,
    )
    if not code:
        code = re.search(
            r"(?i)\bmodel\s*=\s*[\"']([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})[\"']",
            text,
        )
    if not code:
        model_id = model["model_id"]
        escaped_model_id = re.escape(model_id)
        detail_path = urlsplit(document["url"]).path
        expected_heading = re.search(
            rf'(?m)^##\s+{escaped_model_id}\s+\{{% id="{escaped_model_id}" %\}}\s*$',
            text,
        )
        expected_code = re.search(
            rf"(?<![A-Za-z0-9._:/-])`{escaped_model_id}`(?![A-Za-z0-9._:/-])",
            text,
        )
        if (
            detail_path
            != f"/docs/models/{model_id}.md"
            or expected_heading is None
            or expected_code is None
        ):
            raise OfficialModelCatalogError(
                "Google model detail has no verifiable Model code."
            )
    else:
        model_id = code.group(1)
    if model_id not in {model["model_id"], *model.get("aliases", [])}:
        raise OfficialModelCatalogError(
            "Google detail model ID does not match its public catalog entry."
        )
    model["model_id"] = model_id
    model["identity_verified"] = True
    heading = re.search(r"(?m)^#\s+(.+)$", text)
    if heading:
        model["display_name"] = _plain_text(heading.group(1))[:200]
    for pattern, field in (
        (r"Input token limit\**\s*:?\s*([\d,]+)", "max_input_tokens"),
        (r"Output token limit\**\s*:?\s*([\d,]+)", "max_output_tokens"),
        (r"Context window\**\s*:?\s*([\d,]+)", "context_window_tokens"),
    ):
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            model[field] = int(found.group(1).replace(",", ""))
    shared_input = re.search(
        r"shared input up to\s+([\d,]+)\s+tokens?",
        text,
        re.IGNORECASE,
    )
    if shared_input and model["max_input_tokens"] is None:
        model["max_input_tokens"] = int(shared_input.group(1).replace(",", ""))
    if model["max_output_tokens"] is None and re.search(
        r"zero output tokens", text, re.IGNORECASE
    ):
        model["max_output_tokens"] = 0
    if model["max_input_tokens"] is None:
        context = re.search(
            r"(?i)\*Context\*\s+\*\*([\d,.]+\s*[KMB]?\s*tokens?)\*\*", text
        )
        if context:
            model["context_window_tokens"] = _parse_token_quantity(context.group(1))
    supported_data = re.search(
        r"(?is)(?:\*\*Inputs?\*\*|Input modalities:?)\s*(.+?)(?:\*\*Output\*\*|Output modalities:?|$)",
        text,
    )
    if supported_data:
        model["input_modalities"] = [
            item.strip().lower()
            for item in re.split(
                r"[,;]|\s+(?:and|or)\s+",
                _plain_text(supported_data.group(1)),
                flags=re.IGNORECASE,
            )
            if item.strip()
        ]
    output_data = re.search(
        r"(?im)^\s*\*\*Output\*\*\s*([^\r\n]+)", text
    )
    if output_data:
        model["output_modalities"] = [
            item.strip().lower()
            for item in re.split(
                r"[,;]|\s+(?:and|or)\s+",
                _plain_text(output_data.group(1)),
                flags=re.IGNORECASE,
            )
            if item.strip()
        ]
    for section_name, icon_name in (
        ("Capabilities", "handyman"),
        ("Consumption options", "speed"),
    ):
        section = re.search(
            rf'(?is)\{{% icon name="{icon_name}" /%\}}\s*{re.escape(section_name)}'
            rf"(.*?)(?=^\s*---\s*$|\Z)",
            text,
            re.MULTILINE,
        )
        if not section:
            continue
        for match in re.finditer(
            r"\[\*\*([^\]\n]+)\*\*\]\([^)]+\)"
            r"[\s\S]{0,180}?\{% badge\b([^%]*)%\}",
            section.group(1),
        ):
            badge = match.group(2)
            badge_type = re.search(
                r'\btype="(supported|not-supported)"', badge, re.IGNORECASE
            )
            if not badge_type:
                continue
            label = re.search(
                r"\blabel=(.*?)\s+type=",
                badge,
                re.IGNORECASE,
            )
            if label:
                status = _plain_text(label.group(1)).casefold()
            else:
                status = (
                    "supported"
                    if badge_type.group(1).casefold() == "supported"
                    else "not supported"
                )
            category = (
                "Consumption"
                if section_name == "Consumption options"
                else "Capability"
            )
            feature = (
                f"{category}: {_plain_text(match.group(1))}: {status}"
            )
            if feature not in model["supported_features"]:
                model["supported_features"].append(feature[:160])
    if len(model["supported_features"]) > 32:
        raise OfficialModelCatalogError(
            "Google model detail has too many capability fields."
        )
    dimension = re.search(
        r"(?is)Output dimension size.{0,160}?supports:\s*([\d,]+)\s*-\s*([\d,]+)"
        r"(?:.{0,120}?Recommended:\s*([\d,\s]+))?",
        text,
    )
    if dimension:
        model["model_kind"] = "embedding"
        model["output_dimension_min"] = int(dimension.group(1).replace(",", ""))
        model["output_dimension_max"] = int(dimension.group(2).replace(",", ""))
        if dimension.group(3):
            model["output_dimension_recommended"] = [
                int(item.strip().replace(",", ""))
                for item in dimension.group(3).split(",")
                if item.strip().isdigit()
            ]
    if "decision" in model_id:
        model["model_kind"] = "decision"
    warning = text[: max(0, text.lower().find("## quickstart"))].lower()
    if "deprecated" in warning or "no longer available" in warning:
        model["lifecycle"] = "deprecated"
    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_google_model_card(model, document):
    if (
        document.get("url") != model.get("model_card_url")
        or not _allowed_url("google", document.get("url"))
    ):
        raise OfficialModelCatalogError(
            "Google model card URL does not match the model detail."
        )
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", document["content"])
    if not title or model["display_name"].casefold() not in _plain_text(
        title.group(1)
    ).casefold():
        raise OfficialModelCatalogError(
            "Google model card does not identify the selected model."
        )
    context = re.search(
        r"(?i)token context window of up to\s+([\d,.]+\s*[KMB]?)"
        r"(?:\s*tokens?)?",
        document["content"],
    )
    if not context:
        raise OfficialModelCatalogError(
            "Google model card has no recognized context window."
        )
    value = _parse_token_quantity(context.group(1))
    if value is None:
        raise OfficialModelCatalogError(
            "Google model card context window is invalid."
        )
    if model.get("context_window_tokens") is None:
        model["context_window_tokens"] = value
        model.setdefault("field_source_documents", {})[
            "context_window_tokens"
        ] = document
    model["model_card_status"] = "parsed"
    return model


def _parse_google_lineage_reference(model, document):
    reference = _GOOGLE_LINEAGE_REFERENCES.get(model.get("model_id"))
    if (
        reference is None
        or document.get("url") != reference["url"]
        or not _allowed_url("google", document.get("url"))
    ):
        raise OfficialModelCatalogError(
            "Google related model card does not match the configured reference."
        )
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", document["content"])
    if not title or reference["display_name"].casefold() not in _plain_text(
        title.group(1)
    ).casefold():
        raise OfficialModelCatalogError(
            "Google related model card does not identify the reference model."
        )
    text = re.sub(r"\s+", " ", _plain_text(document["content"]))
    relation = re.search(
        rf"\b{re.escape(reference['display_name'])}\s+is based on\s+"
        rf"{re.escape(model['display_name'])}\b",
        text,
        re.IGNORECASE,
    )
    if not relation:
        raise OfficialModelCatalogError(
            "Google related model card does not establish the expected lineage."
        )
    context = re.search(
        r"(?i)token context window of up to\s+([\d,.]+\s*[KMB]?)",
        text,
    )
    output = re.search(
        r"(?i)with a\s+([\d,.]+\s*[KMB]?)\s+token output",
        text,
    )
    reference_specs = []
    if context:
        reference_specs.append(f"context up to {context.group(1)}")
    if output:
        reference_specs.append(f"output {output.group(1)}")
    specs = (
        f"; its model card lists {' and '.join(reference_specs)}"
        if reference_specs
        else ""
    )
    note = (
        f"Closest lineage reference: {reference['display_name']} is based on "
        f"{model['display_name']}{specs}. Reference only; these values do not "
        "replace the selected model's own sourced limits."
    )
    model["description"] = f"{model.get('description', '').strip()} {note}".strip()[
        :1000
    ]
    model["related_model_reference"] = {
        "model_id": reference["model_id"],
        "display_name": reference["display_name"],
        "url": reference["url"],
        "fetched_at": document["fetched_at"],
        "sha256": document["sha256"],
    }
    return model


def _parse_anthropic_detail(model, document):
    text = document["content"]
    match = re.search(
        r"(?im)^.*(?:context window|context length).{0,80}?([\d,.]+\s*[KMB]?\s*tokens?)",
        text,
    )
    if match and model["context_window_tokens"] is None:
        parsed = _parse_token_quantity(match.group(1))
        if parsed is not None:
            model["context_window_tokens"] = parsed
    output = re.search(
        r"(?im)^.*max(?:imum)? output.{0,80}?([\d,.]+\s*[KMB]?\s*tokens?)",
        text,
    )
    if output and model["max_output_tokens"] is None:
        parsed = _parse_token_quantity(output.group(1))
        if parsed is not None:
            model["max_output_tokens"] = parsed
    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_xai_detail(model, document):
    text = document["content"]
    model_name = re.search(
        r"(?im)^\s*-\s+\*\*Model name:\*\*\s*`([^`]+)`\s*$",
        text,
    )
    if not model_name:
        raise OfficialModelCatalogError("xAI model detail has no Model name.")
    official_id = model_name.group(1)
    aliases_match = re.search(
        r"(?im)^\s*-\s+\*\*Aliases:\*\*\s*(.+?)\s*$",
        text,
    )
    aliases = (
        [
            alias
            for alias in re.findall(r"`([^`]+)`", aliases_match.group(1))
            if _MODEL_ID.fullmatch(alias)
        ]
        if aliases_match
        else []
    )
    if len(aliases) > 32:
        raise OfficialModelCatalogError("xAI model detail has too many aliases.")
    if official_id != model["model_id"] and official_id not in aliases:
        raise OfficialModelCatalogError(
            "xAI detail model ID does not match its public catalog entry."
        )
    aliases = set(aliases)
    if official_id != model["model_id"]:
        aliases.add(model["model_id"])
        model["model_id"] = official_id
    model["aliases"] = sorted(
        alias for alias in aliases if alias != model["model_id"]
    )
    model["identity_verified"] = True
    model["lifecycle"] = "active"

    heading = re.search(r"(?m)^#\s+(.+)$", text)
    if heading:
        model["display_name"] = _plain_text(heading.group(1))[:200]
    summary = re.search(r"(?m)^#\s+[^\r\n]+\s*\n+([^\r\n#][^\r\n]+)", text)
    if summary:
        model["description"] = _plain_text(summary.group(1))[:1000]

    context = re.search(
        r"(?im)^\s*-\s+\*\*Context window:\*\*\s*(.+?)\s*$",
        text,
    )
    if context:
        parsed_context = _parse_token_quantity(context.group(1))
        if parsed_context is not None:
            model["context_window_tokens"] = parsed_context

    modalities = re.search(
        r"(?im)^\s*-\s+\*\*Modalities:\*\*\s*(.+?)\s*$",
        text,
    )
    if modalities:
        parts = re.split(r"\s*(?:->|\u2192)\s*", _plain_text(modalities.group(1)))
        if len(parts) == 2:
            model["input_modalities"] = [
                item.strip().lower()
                for item in re.split(r"[,;]", parts[0])
                if item.strip()
            ]
            model["output_modalities"] = [
                item.strip().lower()
                for item in re.split(r"[,;]", parts[1])
                if item.strip()
            ]

    batch_api = re.search(
        r"(?im)^\s*-\s+\*\*Batch API:\*\*\s*(Supported|Not supported)\s*$",
        text,
    )
    if batch_api:
        value = batch_api.group(1).casefold()
        model["supported_endpoints"].append(
            f"Batch API: {value}"
        )

    capabilities = re.search(
        r"(?ims)^##\s+Capabilities\s*\n(.*?)(?=^##\s+|\Z)",
        text,
    )
    if capabilities:
        for line in capabilities.group(1).splitlines():
            if not line.lstrip().startswith("- "):
                continue
            feature = _plain_text(line.lstrip()[2:])
            if feature:
                model["supported_features"].append(feature[:160])
        if len(model["supported_features"]) > 32:
            raise OfficialModelCatalogError(
                "xAI model detail has too many capability fields."
            )

    lifecycle = re.search(
        r"(?im)^\s*-\s+\*\*(?:Lifecycle|Status):\*\*\s*"
        r"(active|preview|deprecated|retired|shutdown)\s*$",
        text,
    )
    if lifecycle:
        status = lifecycle.group(1).casefold()
        model["lifecycle"] = "shutdown" if status == "retired" else status
    elif re.search(r"(?im)^#{2,4}\s+(?:Deprecated|Retired)\b", text):
        model["lifecycle"] = "deprecated"

    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_alibaba_index(document):
    page = _parse_mistral_html(document["content"])
    checked_at = _checked_at(document["fetched_at"])
    models = {}
    for href, label in page.model_links:
        try:
            parsed = urlsplit(href)
        except ValueError:
            continue
        path = parsed.path
        if (
            parsed.scheme
            or parsed.netloc
            or parsed.query
            or parsed.fragment
            or not re.fullmatch(
                r"/zh/model-studio/[A-Za-z0-9][A-Za-z0-9._-]{0,127}",
                path,
            )
        ):
            continue
        model_id = _plain_text(label)
        if (
            not _MODEL_ID.fullmatch(model_id)
            or not model_id.casefold().startswith(("qwen", "tongyi"))
        ):
            continue
        details_url = urljoin(_SOURCE_CONFIG["alibaba"]["index_url"], path)
        if not _allowed_url("alibaba", details_url):
            continue
        key = model_id.casefold()
        existing = models.get(key)
        if existing is not None and existing["details_url"] != details_url:
            raise OfficialModelCatalogError(
                "Alibaba public model index has conflicting model links."
            )
        model = _empty_model(
            "alibaba",
            model_id,
            model_id,
            "",
            details_url,
            checked_at,
        )
        model["identity_verified"] = False
        model["details_url"] = details_url
        models[key] = model
    if not models:
        raise OfficialModelCatalogError(
            "Alibaba public text-generation model IDs were not found."
        )
    return list(models.values())


def _html_document_text(page):
    return re.sub(r"\s+", " ", " ".join(page.text)).strip()


def _unique_labeled_token_value(text, pattern):
    values = {
        parsed
        for value in re.findall(pattern, text, re.IGNORECASE)
        if (parsed := _parse_token_quantity(value)) is not None
    }
    return next(iter(values)) if len(values) == 1 else None


def _parse_alibaba_detail(model, document):
    if document["url"] != model.get("details_url"):
        raise OfficialModelCatalogError(
            "Alibaba model detail URL does not match its catalog entry."
        )
    page = _parse_mistral_html(document["content"])
    text = _html_document_text(page)
    model_id_match = re.search(
        r"模型调用\s*ID\s*[（(]\s*model\s*参数取值[）)]\s*[:：]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})",
        text,
        re.IGNORECASE,
    )
    if model_id_match:
        identity_matches = (
            model_id_match.group(1).casefold() == model["model_id"].casefold()
        )
    else:
        title_matches = (
            _plain_text(page.title or "").casefold()
            == model["model_id"].casefold()
        )
        supplier_matches = re.search(
            re.escape(model["model_id"])
            + r"\s*模型的推理服务供应商为阿里云百炼",
            text,
            re.IGNORECASE,
        )
        identity_matches = title_matches and supplier_matches is not None
    if not identity_matches:
        raise OfficialModelCatalogError(
            "Alibaba model detail has no matching official model identity."
        )

    model["identity_verified"] = True
    model["display_name"] = _plain_text(page.title or model["display_name"])[:200]
    model["description"] = _plain_text(page.description)[:1000]
    aliases = set(model.get("aliases", []))
    for match in re.finditer(
        r"快照版本\s*[：:]\s*"
        r"([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})"
        r".{0,120}?(?:别名|alias)\s*[：:]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9._:/-]{0,255})",
        text,
        re.IGNORECASE,
    ):
        for alias in match.groups():
            if alias.casefold() != model["model_id"].casefold():
                aliases.add(alias)
    model["aliases"] = sorted(aliases)

    for field, pattern in (
        (
            "context_window_tokens",
            r"上下文长度\s*[：:]?\s*([\d,.]+\s*[KMB]?)",
        ),
        (
            "max_input_tokens",
            r"最大输入长度(?:\s*[（(]思考模式下[）)])?"
            r"\s*[：:]?\s*([\d,.]+\s*[KMB]?)",
        ),
        (
            "max_output_tokens",
            r"最大输出长度(?:\s*[（(]思考模式下[）)])?"
            r"\s*[：:]?\s*([\d,.]+\s*[KMB]?)",
        ),
    ):
        model[field] = _unique_labeled_token_value(text, pattern)
    if re.search(r"(?:已下线|不再维护|已废弃)", text):
        model["lifecycle"] = "deprecated"

    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_zhipu_index(document):
    checked_at = _checked_at(document["fetched_at"])
    models = {}
    pattern = re.compile(
        r"(?m)^\s*-\s+\[([^\]]+)\]"
        r"\((https://docs\.bigmodel\.cn/cn/guide/models/[^)]+\.md)\)\s*$"
    )
    for match in pattern.finditer(document["content"]):
        display_name, details_url = match.groups()
        try:
            parsed = urlsplit(details_url)
        except ValueError:
            continue
        if not _allowed_url("zhipu", details_url):
            continue
        slug = parsed.path.rsplit("/", 1)[-1][:-3]
        if not slug.casefold().startswith("glm-") or not _MODEL_ID.fullmatch(slug):
            continue
        model_kind = (
            "unsupported"
            if "/image-generation/" in parsed.path or slug.casefold() == "glm-ocr"
            else "generation"
        )
        model = _empty_model(
            "zhipu",
            slug,
            display_name,
            "",
            details_url,
            checked_at,
        )
        model["identity_verified"] = False
        model["model_kind"] = model_kind
        model["details_url"] = details_url
        models.setdefault(slug.casefold(), model)
    if not models:
        raise OfficialModelCatalogError(
            "Zhipu public model documentation links were not found."
        )
    return list(models.values())


def _zhipu_model_code_values(text):
    usage = re.search(
        r"(?ms)^##\s*如何使用\s*(.*?)(?=^##\s|\Z)",
        text,
    )
    api_usage = (
        re.search(
            r"(?ms)^####\s+\*\*模型 API\*\*\s*(.*?)(?=^####\s|\Z)",
            usage.group(1),
        )
        if usage
        else None
    )
    model_code = (
        re.search(
            r"(?im)^\s*\*\*Model Code\*\*\s*[:：]\s*(.*?)\s*$",
            api_usage.group(1),
        )
        if api_usage
        else None
    )
    if model_code is None:
        return None
    return {
        value
        for value in re.findall(r"`([^`]+)`", model_code.group(1))
        if _MODEL_ID.fullmatch(value)
        and value.casefold().startswith("glm-")
    }


def _zhipu_api_model_ids(text):
    documented_codes = _zhipu_model_code_values(text)
    if documented_codes is not None:
        return documented_codes
    return {
        value
        for value in re.findall(
            r"""(?i)["']model["']\s*:\s*["'](glm-[A-Za-z0-9._:/-]+)["']""",
            text,
        )
        if _MODEL_ID.fullmatch(value)
    }


def _expand_zhipu_model_codes(models, details):
    expanded = list(models)
    seen = {
        (model["provider"], model["model_id"].casefold())
        for model in models
    }
    for model in models:
        detail_url = model.get("details_url", model["docs_url"])
        detail = details.get(detail_url)
        if detail is None:
            continue
        model_codes = _zhipu_model_code_values(detail["content"]) or set()
        if model["model_id"].casefold() not in {
            code.casefold() for code in model_codes
        }:
            continue
        for model_code in sorted(model_codes, key=str.casefold):
            key = (model["provider"], model_code.casefold())
            if key in seen:
                continue
            sibling = deepcopy(model)
            sibling["model_id"] = model_code
            sibling["display_name"] = model_code
            sibling["description"] = ""
            sibling["aliases"] = []
            sibling["identity_verified"] = False
            expanded.append(sibling)
            seen.add(key)
    return expanded


def _zhipu_card_value(text, label):
    match = re.search(
        rf"(?im)^>\s*\[card\]\s*{re.escape(label)}\s*\r?\n"
        rf">\s*\r?\n>\s*([^\r\n]+)",
        text,
    )
    return match.group(1).strip() if match else ""


def _parse_zhipu_detail(model, document):
    if document["url"] != model.get("details_url"):
        raise OfficialModelCatalogError(
            "Zhipu model detail URL does not match its catalog entry."
        )
    text = document["content"]
    model_codes = _zhipu_api_model_ids(text)
    if model["model_id"].casefold() not in {
        code.casefold() for code in model_codes
    }:
        raise OfficialModelCatalogError(
            "Zhipu model detail has no matching explicit API model ID."
        )

    model["identity_verified"] = True
    heading = re.search(r"(?m)^#\s+(.+?)\s*$", text)
    if heading:
        model["display_name"] = (
            model["model_id"]
            if len(model_codes) > 1
            else _plain_text(heading.group(1))[:200]
        )
    overview = re.search(
        r"(?ms)^##\s*概览\s*\n(.*?)(?=^##\s|\Z)",
        text,
    )
    if overview:
        model["description"] = _plain_text(overview.group(1))[:1000]
    for field, label in (
        ("context_window_tokens", "上下文窗口"),
        ("max_output_tokens", "最大输出"),
    ):
        value = _zhipu_card_value(text, label)
        parsed_value = _parse_token_quantity(value) if value else None
        if parsed_value is not None:
            model[field] = parsed_value
    if model["context_window_tokens"] is None:
        model["context_window_tokens"] = _unique_labeled_token_value(
            text,
            r"([\d,.]+\s*[KMB]?)\s*上下文(?:窗口|长度)",
        )
    if model["max_output_tokens"] is None:
        model["max_output_tokens"] = _unique_labeled_token_value(
            text,
            r"最大输出\s*(?:tokens?)?\s*(?:为|[:：])?\s*"
            r"([\d,.]+\s*[KMB]?)",
        )

    input_modalities = _zhipu_card_value(text, "输入模态")
    output_modalities = _zhipu_card_value(text, "输出模态")
    if not input_modalities:
        modalities = re.search(
            r"(?:仅)?支持处理\s*([^，。；\n]+?)\s*模态信息",
            text,
        )
        if modalities:
            input_modalities = modalities.group(1)
    modality_names = {
        "文本": "text",
        "图像": "image",
        "视频": "video",
        "音频": "audio",
        "文件": "file",
        "embedding": "embedding",
    }
    for value, field in (
        (input_modalities, "input_modalities"),
        (output_modalities, "output_modalities"),
    ):
        if value:
            normalized = [
                modality_names.get(item.strip().casefold(), item.strip().lower())
                for item in re.split(r"[、，,;；]|\s*(?:和|与)\s*", value)
                if item.strip()
            ]
            model[field] = sorted(set(normalized))

    usage = re.search(
        r"(?ms)^##\s*如何使用\s*(.*?)(?=^##\s|\Z)",
        text,
    )
    if usage:
        api_usage = re.search(
            r"(?ms)^####\s+\*\*模型 API\*\*\s*(.*?)(?=^####\s|\Z)",
            usage.group(1),
        )
        if api_usage:
            for line in api_usage.group(1).splitlines():
                if not line.lstrip().startswith("|"):
                    continue
                cells = _split_table_row(line)
                if (
                    len(cells) >= 2
                    and "协议" in cells[0]
                    and "类型" not in cells[0]
                    and not set(cells[0]) <= {"-", ":"}
                ):
                    endpoint = _plain_text(cells[0])
                    if (
                        endpoint
                        and endpoint not in model["supported_endpoints"]
                        and len(model["supported_endpoints"]) < 16
                    ):
                        model["supported_endpoints"].append(endpoint)

    capabilities = re.search(
        r"(?ms)^##\s*能力支持\s*(.*?)(?=^##\s|\Z)",
        text,
    )
    if capabilities:
        for line in capabilities.group(1).splitlines():
            if not line.lstrip().startswith(("* ", "- ")):
                continue
            feature = _plain_text(line.lstrip()[2:])
            if feature and feature not in model["supported_features"]:
                model["supported_features"].append(feature[:160])
    reasoning_efforts = re.search(
        r"(?im)^\|\s*`?reasoning_effort`?\s*\|\s*([^|\r\n]+)",
        text,
    )
    if reasoning_efforts:
        values = ", ".join(
            re.findall(r"`([^`]+)`", reasoning_efforts.group(1))
        )
        if values:
            feature = f"reasoning_effort: {values}"
            if feature not in model["supported_features"]:
                model["supported_features"].append(feature)
    if len(model["supported_features"]) > 32:
        raise OfficialModelCatalogError(
            "Zhipu model detail has too many capability fields."
        )
    lower = text.casefold()
    if re.search(r"(?:deprecated|retired|已下线|已废弃|不再维护)", lower):
        model["lifecycle"] = "deprecated"
    elif "preview" in lower or "预览" in lower:
        model["lifecycle"] = "preview"

    model["source_document_url"] = document["url"]
    model["source_document_fetched_at"] = document["fetched_at"]
    model["source_document_sha256"] = document["sha256"]
    return model


def _parse_documents(documents):
    indexes = {}
    details = {}
    unavailable_details = {}
    capabilities = {}
    model_cards = {}
    for document in documents:
        provider = document["provider"]
        if document["kind"] == "index":
            indexes[provider] = document
        elif document["kind"] == "detail":
            details[document["url"]] = document
        elif document["kind"] == "detail_unavailable":
            unavailable_details[document["url"]] = document
        elif document["kind"] == "capability":
            capabilities[document["url"]] = document
        elif document["kind"] == "model_card":
            model_cards[document["url"]] = document
    models = []
    for provider, document in indexes.items():
        parsers = {
            "openai": _parse_openai_index,
            "anthropic": _parse_anthropic_index,
            "google": _parse_google_index,
            "alibaba": _parse_alibaba_index,
            "zhipu": _parse_zhipu_index,
            "deepseek": _parse_deepseek_index,
            "xai": _parse_xai_index,
            "mistral": _parse_mistral_index,
        }
        provider_models = parsers[provider](document)
        if provider == "zhipu":
            provider_models = _expand_zhipu_model_codes(
                provider_models,
                details,
            )
        for model in provider_models:
            details_url = model.get("details_url", model["docs_url"])
            detail = details.get(details_url)
            if provider == "deepseek":
                model["detail_status"] = "parsed"
            elif detail:
                try:
                    detail_parsers = {
                        "openai": _parse_openai_detail,
                        "anthropic": _parse_anthropic_detail,
                        "google": _parse_google_detail,
                        "alibaba": _parse_alibaba_detail,
                        "zhipu": _parse_zhipu_detail,
                        "xai": _parse_xai_detail,
                        "mistral": _parse_mistral_detail,
                    }
                    model = detail_parsers[provider](model, detail)
                    model["detail_status"] = "parsed"
                except OfficialModelCatalogError:
                    model["identity_verified"] = False
                    model["detail_status"] = "unrecognized"
            elif details_url in unavailable_details:
                model["detail_status"] = "unavailable"
                model["detail_fetch_status"] = unavailable_details[details_url][
                    "content"
                ]
            else:
                model["detail_status"] = "index only"
            model_card_url = model.get("model_card_url")
            model_card = model_cards.get(model_card_url)
            if provider == "google" and model_card is not None:
                try:
                    model = _parse_google_model_card(model, model_card)
                except OfficialModelCatalogError:
                    model["model_card_status"] = "unrecognized"
            lineage_reference = _GOOGLE_LINEAGE_REFERENCES.get(
                model.get("model_id")
            )
            lineage_card = (
                model_cards.get(lineage_reference["url"])
                if provider == "google" and lineage_reference
                else None
            )
            if lineage_card is not None:
                try:
                    model = _parse_google_lineage_reference(
                        model,
                        lineage_card,
                    )
                except OfficialModelCatalogError:
                    model["lineage_reference_status"] = "unrecognized"
            capability_url = _capability_url(provider, model)
            capability = capabilities.get(capability_url)
            if capability is not None:
                try:
                    if provider == "mistral":
                        model = _parse_mistral_embedding_capability(
                            model,
                            capability,
                        )
                    if model.get("capability_status") is None:
                        model["capability_status"] = "parsed"
                except OfficialModelCatalogError:
                    model["capability_status"] = "unrecognized"
            model["source_url"] = model["docs_url"]
            selected_documents = [
                source
                for source in documents
                if source["provider"] == provider
                and (
                    source["kind"] in {"index", "pricing"}
                    or (
                        source["kind"] == "detail"
                        and source["url"] == details_url
                    )
                    or (
                        source["kind"] == "detail_unavailable"
                        and source["url"] == details_url
                    )
                    or (
                        source["kind"] == "capability"
                        and source["url"] == capability_url
                    )
                    or (
                        source["kind"] == "model_card"
                        and source["url"] == model_card_url
                    )
                    or (
                        source["kind"] == "model_card"
                        and lineage_reference
                        and source["url"] == lineage_reference["url"]
                    )
                )
            ]
            model["source_documents"] = [
                {
                    "kind": source["kind"],
                    "url": source["url"],
                    "fetched_at": source["fetched_at"],
                    "sha256": source["sha256"],
                }
                for source in selected_documents
            ]
            pricing_document = next(
                (
                    source
                    for source in selected_documents
                    if source["kind"] == "pricing"
                ),
                None,
            )
            if pricing_document is None and provider in {"deepseek", "xai"}:
                pricing_document = document
            model["pricing"] = _parse_model_pricing(model, pricing_document)
            model["field_coverage"] = build_catalog_field_coverage(
                model,
                selected_documents,
                pricing_document=(
                    pricing_document if model["pricing"] else None
                ),
            )
            model.pop("details_url", None)
            model["checked_at"] = _checked_at(document["fetched_at"])
            models.append(model)
    return models


def match_catalog_model(request_model_id, models):
    """Match only an explicitly listed ID or a documented namespace spelling."""
    if not isinstance(request_model_id, str) or not _MODEL_ID.fullmatch(request_model_id):
        return {"status": "unmatched", "matches": []}
    matches = []
    for model in models:
        official_ids = [model["model_id"], *model.get("aliases", [])]
        if request_model_id == model["model_id"]:
            matches.append({"model": deepcopy(model), "basis": "exact official ID"})
            continue
        if request_model_id in model.get("aliases", []):
            matches.append({"model": deepcopy(model), "basis": "documented alias"})
            continue
        if request_model_id.startswith("models/") and request_model_id[7:] in official_ids:
            basis = (
                "documented alias"
                if request_model_id[7:] != model["model_id"]
                else "Google models/ prefix"
            )
            matches.append({"model": deepcopy(model), "basis": basis})
            continue
        if "/" in request_model_id:
            prefix, suffix = request_model_id.split("/", 1)
            namespaces = _PROVIDER_NAMESPACES.get(model["provider"], set())
            if prefix.lower() in namespaces and suffix in official_ids:
                basis = (
                    "documented alias"
                    if suffix != model["model_id"]
                    else "known vendor namespace suffix"
                )
                matches.append(
                    {"model": deepcopy(model), "basis": basis}
                )
    unique = {}
    for match in matches:
        model = match["model"]
        key = (model["provider"], model["model_id"])
        unique.setdefault(key, match)
    matches = list(unique.values())
    if len(matches) == 1:
        return {"status": "matched", "matches": matches}
    return {
        "status": "ambiguous" if matches else "unmatched",
        "matches": matches,
    }


def match_catalog_routes(routes, models):
    """Match safe route descriptors against official IDs and model kinds."""
    if not isinstance(routes, dict) or not 1 <= len(routes) <= _MAX_ROUTE_SCAN_ROUTES:
        raise OfficialModelCatalogError("Configured route list is invalid.")
    results = []
    for route_id, route in routes.items():
        if (
            not isinstance(route_id, str)
            or not route_id
            or len(route_id) > 128
            or any(not character.isprintable() for character in route_id)
            or not isinstance(route, dict)
            or set(route) != {"request_model_id", "expected_kind"}
            or not isinstance(route["request_model_id"], str)
            or not _MODEL_ID.fullmatch(route["request_model_id"])
            or not isinstance(route["expected_kind"], str)
            or route["expected_kind"] not in {"generation", "decision", "embedding"}
        ):
            raise OfficialModelCatalogError("Configured route list is invalid.")

        match_result = match_catalog_model(route["request_model_id"], models)
        match = (
            match_result["matches"][0]
            if match_result["status"] == "matched"
            else None
        )
        status = match_result["status"]
        model = match["model"] if match is not None else None
        if model is not None and model["model_kind"] != route["expected_kind"]:
            status = "kind_mismatch"
        results.append(
            {
                "route_id": route_id,
                "request_model_id": route["request_model_id"],
                "expected_kind": route["expected_kind"],
                "status": status,
                "basis": match["basis"] if match is not None else "",
                "model": model,
            }
        )
    return results


def _source_documents(snapshot):
    if (
        not isinstance(snapshot, dict)
        or set(snapshot) != {"version", "refreshed_at", "documents"}
        or snapshot["version"] != _CACHE_VERSION
        or not isinstance(snapshot["documents"], list)
        or not 1 <= len(snapshot["documents"]) <= _MAX_DOCUMENTS
    ):
        raise OfficialModelCatalogError("Public model catalog cache is invalid.")
    if (
        isinstance(snapshot["version"], bool)
        or not isinstance(snapshot["version"], int)
        or not isinstance(snapshot["refreshed_at"], str)
    ):
        raise OfficialModelCatalogError("Public model catalog cache is invalid.")
    try:
        datetime.fromisoformat(snapshot["refreshed_at"])
    except ValueError as exc:
        raise OfficialModelCatalogError(
            "Public model catalog cache timestamp is invalid."
        ) from exc
    seen = set()
    documents = []
    for item in snapshot["documents"]:
        if (
            not isinstance(item, dict)
            or set(item) != {"provider", "kind", "url", "fetched_at", "sha256", "content"}
        ):
            raise OfficialModelCatalogError("Public model catalog document is invalid.")
        provider = item["provider"]
        if (
            not isinstance(provider, str)
            or provider not in _SOURCE_CONFIG
            or not isinstance(item["kind"], str)
                or item["kind"]
                not in {
                    "index",
                    "detail",
                    "detail_unavailable",
                    "pricing",
                    "capability",
                    "model_card",
                }
            or not _allowed_url(provider, item["url"])
            or not isinstance(item["content"], str)
            or not isinstance(item["sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
        ):
            raise OfficialModelCatalogError("Public model catalog document is invalid.")
        fetched_at = item["fetched_at"]
        if not isinstance(fetched_at, str):
            raise OfficialModelCatalogError("Public model catalog document is invalid.")
        try:
            datetime.fromisoformat(fetched_at)
        except ValueError as exc:
            raise OfficialModelCatalogError(
                "Public model catalog document timestamp is invalid."
            ) from exc
        raw = item["content"].encode("utf-8")
        if len(raw) > _MAX_DOCUMENT_BYTES or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise OfficialModelCatalogError("Public model catalog document hash is invalid.")
        key = (provider, item["url"])
        if key in seen:
            raise OfficialModelCatalogError("Public model catalog has duplicate documents.")
        seen.add(key)
        documents.append(dict(item))
    return documents


def validate_catalog_cache(snapshot):
    documents = _source_documents(snapshot)
    encoded_size = len(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    if encoded_size > _MAX_CACHE_BYTES:
        raise OfficialModelCatalogError("Public model catalog cache exceeds its size limit.")
    return {
        "refreshed_at": snapshot["refreshed_at"],
        "documents": documents,
        "models": _parse_documents(documents),
    }


def load_catalog_cache(profile_path):
    path = catalog_cache_path(profile_path)
    try:
        with open_regular_file(path, binary=True) as stream:
            raw = stream.read(_MAX_CACHE_BYTES + 1)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise OfficialModelCatalogError("Public model catalog cache could not be read.") from exc
    if len(raw) > _MAX_CACHE_BYTES:
        raise OfficialModelCatalogError("Public model catalog cache exceeds its size limit.")
    try:
        snapshot = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise OfficialModelCatalogError("Public model catalog cache is invalid JSON.") from exc
    return validate_catalog_cache(snapshot)


def _retained_expanded_documents(
    profile_path,
    indexed_models,
    refreshed_documents,
    refreshed_keys=(),
):
    previous = load_catalog_cache(profile_path)
    if previous is None:
        return []

    already_refreshed = {
        (document["provider"], document["url"])
        for document in refreshed_documents
    }
    already_refreshed.update(refreshed_keys)
    listed_details = set()
    listed_capabilities = set()
    for model in indexed_models:
        provider = model["provider"]
        detail_url = model.get("details_url", model["docs_url"])
        if detail_url != _SOURCE_CONFIG[provider]["index_url"]:
            listed_details.add((provider, detail_url))
        capability_url = _capability_url(provider, model)
        if capability_url:
            listed_capabilities.add((provider, capability_url))
    listed_pricing = {
        (provider, source["pricing_url"])
        for provider, source in _SOURCE_CONFIG.items()
        if source.get("pricing_url")
    }

    retained = []
    for document in previous["documents"]:
        key = (document["provider"], document["url"])
        if key in already_refreshed:
            continue
        kind = document["kind"]
        if (
            kind in {"detail", "detail_unavailable"}
            and key in listed_details
        ) or (kind == "capability" and key in listed_capabilities) or (
            kind == "pricing" and key in listed_pricing
        ):
            retained.append(document)
    return retained


def _fetch_document(
    provider,
    kind,
    url,
    opener,
    fetched_at,
    *,
    allow_blocked_detail_redirect=False,
):
    content = fetch_public_markdown(
        provider,
        url,
        opener=opener,
        allow_blocked_detail_redirect=allow_blocked_detail_redirect,
    )
    return _document(provider, kind, url, content, fetched_at)


def _fetch_full_catalog_detail(provider, url, opener, fetched_at):
    for attempt in range(1, _FETCH_ATTEMPTS + 1):
        try:
            return _fetch_document(
                provider,
                "detail",
                url,
                opener,
                fetched_at,
                allow_blocked_detail_redirect=True,
            )
        except OfficialModelDetailNotFound as exc:
            return _document(
                provider,
                "detail_unavailable",
                url,
                f"HTTP {exc.status_code}",
                fetched_at,
            )
        except OfficialModelDetailRedirectBlocked:
            if attempt < _FETCH_ATTEMPTS:
                time.sleep(_RETRY_DELAY_SECONDS * attempt)
                continue
            return _document(
                provider,
                "detail_unavailable",
                url,
                "blocked_redirect",
                fetched_at,
            )


def _save_catalog_snapshot(profile_path, documents, refreshed_at):
    snapshot = {
        "version": _CACHE_VERSION,
        "refreshed_at": refreshed_at,
        "documents": documents,
    }
    result = validate_catalog_cache(snapshot)
    content = json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, indent=2
    ) + "\n"
    if len(content.encode("utf-8")) > _MAX_CACHE_BYTES:
        raise OfficialModelCatalogError("Public model catalog cache exceeds its size limit.")
    try:
        write_text_atomically(catalog_cache_path(profile_path), content)
    except (OSError, ValueError) as exc:
        raise OfficialModelCatalogError(
            "Public model catalog cache could not be saved."
        ) from exc
    return result


def _ensure_document_budget(documents, refreshed_at):
    if len(documents) > _MAX_DOCUMENTS:
        raise OfficialModelCatalogError(
            "Public model catalog document budget exceeded."
        )
    snapshot = {
        "version": _CACHE_VERSION,
        "refreshed_at": refreshed_at,
        "documents": documents,
    }
    encoded_size = len(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    if encoded_size > _MAX_CACHE_BYTES:
        raise OfficialModelCatalogError(
            "Public model catalog cache exceeds its size limit."
        )


def refresh_catalog(profile_path, request_model_id, opener=None):
    """Refresh all supported official indexes and the selected model detail."""
    fetched_at = _now()
    documents = []
    for provider, source in _SOURCE_CONFIG.items():
        documents.append(
            _fetch_document(
                provider, "index", source["index_url"], opener, fetched_at
            )
        )
    indexed_models = _parse_documents(documents)
    match = match_catalog_model(request_model_id, indexed_models)
    if match["status"] == "matched":
        selected = match["matches"][0]["model"]
        detail_url = selected["docs_url"]
        if detail_url != _SOURCE_CONFIG[selected["provider"]]["index_url"]:
            documents.append(
                _fetch_document(
                    selected["provider"], "detail", detail_url, opener, fetched_at
                )
            )
        if selected["provider"] == "google":
            detail_models = _parse_documents(documents)
            detail_match = match_catalog_model(request_model_id, detail_models)
            if detail_match["status"] == "matched":
                detail_model = detail_match["matches"][0]["model"]
                model_card_url = detail_model.get("model_card_url")
                if model_card_url:
                    documents.append(
                        _fetch_document(
                            "google",
                            "model_card",
                            model_card_url,
                            opener,
                            fetched_at,
                        )
                    )
                lineage_reference = _GOOGLE_LINEAGE_REFERENCES.get(
                    detail_model["model_id"]
                )
                if lineage_reference:
                    documents.append(
                        _fetch_document(
                            "google",
                            "model_card",
                            lineage_reference["url"],
                            opener,
                            fetched_at,
                        )
                    )
        pricing_url = _SOURCE_CONFIG[selected["provider"]].get("pricing_url")
        if pricing_url:
            documents.append(
                _fetch_document(
                    selected["provider"], "pricing", pricing_url, opener, fetched_at
                )
            )
        capability_url = _capability_url(selected["provider"], selected)
        if capability_url:
            documents.append(
                _fetch_document(
                    selected["provider"],
                    "capability",
                    capability_url,
                    opener,
                    fetched_at,
                )
            )
    retained_documents = _retained_expanded_documents(
        profile_path,
        indexed_models,
        documents,
    )
    documents.extend(retained_documents)
    _ensure_document_budget(documents, fetched_at)
    return _save_catalog_snapshot(profile_path, documents, fetched_at)


def _fetch_full_catalog_details(
    detail_candidates,
    opener,
    fetched_at,
    existing_documents,
):
    candidates = sorted(detail_candidates.values())
    documents = []
    for offset in range(0, len(candidates), _FULL_CATALOG_FETCH_BATCH_SIZE):
        batch = candidates[offset : offset + _FULL_CATALOG_FETCH_BATCH_SIZE]
        if opener is not None or len(batch) < 2:
            batch_documents = [
                _fetch_full_catalog_detail(
                    provider,
                    url,
                    opener,
                    fetched_at,
                )
                for provider, url in batch
            ]
        else:
            workers = min(_FULL_CATALOG_FETCH_WORKERS, len(batch))
            with ThreadPoolExecutor(
                max_workers=workers,
                thread_name_prefix="public-model-doc",
            ) as executor:
                batch_documents = list(
                    executor.map(
                        _fetch_full_catalog_detail,
                        [provider for provider, _ in batch],
                        [url for _, url in batch],
                        [None] * len(batch),
                        [fetched_at] * len(batch),
                    )
                )
        documents.extend(batch_documents)
        _ensure_document_budget(existing_documents + documents, fetched_at)
    return documents


def refresh_catalog_routes(
    profile_path,
    routes,
    opener=None,
    *,
    include_all_model_details=False,
):
    """Refresh route details, or every detail listed by the supported indexes."""
    if not isinstance(routes, dict) or not 1 <= len(routes) <= _MAX_ROUTE_SCAN_ROUTES:
        raise OfficialModelCatalogError("Configured route list is invalid.")
    if not isinstance(include_all_model_details, bool):
        raise OfficialModelCatalogError("Full catalog mode must be boolean.")
    fetched_at = _now()
    documents = [
        _fetch_document(provider, "index", source["index_url"], opener, fetched_at)
        for provider, source in _SOURCE_CONFIG.items()
    ]
    _ensure_document_budget(documents, fetched_at)
    indexed_models = _parse_documents(documents)
    route_matches = match_catalog_routes(routes, indexed_models)

    detail_candidates = {}
    if include_all_model_details:
        for model in indexed_models:
            provider = model["provider"]
            detail_url = model.get("details_url", model["docs_url"])
            if detail_url == _SOURCE_CONFIG[provider]["index_url"]:
                continue
            detail_candidates.setdefault(
                (provider, detail_url),
                (provider, detail_url),
            )
    else:
        for result in route_matches:
            if result["status"] != "matched":
                continue
            model = result["model"]
            provider = model["provider"]
            detail_url = model.get("details_url", model["docs_url"])
            if detail_url == _SOURCE_CONFIG[provider]["index_url"]:
                continue
            detail_candidates.setdefault(
                (provider, detail_url),
                (provider, detail_url),
            )

    capability_candidates = {}
    capability_models = (
        indexed_models
        if include_all_model_details
        else [
            result["model"]
            for result in route_matches
            if result["status"] == "matched" and result["model"] is not None
        ]
    )
    for model in capability_models:
        if model.get("model_kind") != "embedding":
            continue
        provider = model["provider"]
        capability_url = _capability_url(provider, model)
        if capability_url:
            capability_candidates[(provider, capability_url)] = capability_url

    pricing_providers = (
        set(_SOURCE_CONFIG)
        if include_all_model_details
        else {
            result["model"]["provider"]
            for result in route_matches
            if result["status"] == "matched" and result["model"] is not None
        }
    )
    pricing_candidates = {
        (provider, source["pricing_url"]): (provider, source["pricing_url"])
        for provider, source in _SOURCE_CONFIG.items()
        if provider in pricing_providers and source.get("pricing_url")
    }
    refreshed_keys = {
        *detail_candidates,
        *capability_candidates,
        *pricing_candidates,
    }
    retained_documents = (
        []
        if include_all_model_details
        else _retained_expanded_documents(
            profile_path,
            indexed_models,
            documents,
            refreshed_keys,
        )
    )

    expected_documents = (
        len(documents)
        + len(retained_documents)
        + len(detail_candidates)
        + len(capability_candidates)
        + len(pricing_candidates)
    )
    if expected_documents > _MAX_DOCUMENTS:
        raise OfficialModelCatalogError(
            "Public model catalog document budget exceeded."
        )
    documents.extend(retained_documents)
    _ensure_document_budget(documents, fetched_at)
    if include_all_model_details:
        detail_documents = _fetch_full_catalog_details(
            detail_candidates,
            opener,
            fetched_at,
            documents,
        )
        documents.extend(detail_documents)
    else:
        for provider, detail_url in detail_candidates.values():
            documents.append(
                _fetch_document(
                    provider,
                    "detail",
                    detail_url,
                    opener,
                    fetched_at,
                )
            )
            _ensure_document_budget(documents, fetched_at)

    detail_models = _parse_documents(documents)
    detail_route_matches = match_catalog_routes(routes, detail_models)
    model_card_candidates = {}
    for result in detail_route_matches:
        if result["status"] != "matched":
            continue
        model = result["model"]
        model_card_url = model.get("model_card_url")
        if model_card_url and model["provider"] == "google":
            model_card_candidates[model_card_url] = model_card_url
        lineage_reference = _GOOGLE_LINEAGE_REFERENCES.get(model.get("model_id"))
        if lineage_reference and model["provider"] == "google":
            model_card_candidates[lineage_reference["url"]] = (
                lineage_reference["url"]
            )
    for model_card_url in sorted(model_card_candidates):
        documents.append(
            _fetch_document(
                "google",
                "model_card",
                model_card_url,
                opener,
                fetched_at,
            )
        )
        _ensure_document_budget(documents, fetched_at)

    for (provider, _), capability_url in sorted(capability_candidates.items()):
        documents.append(
            _fetch_document(
                provider,
                "capability",
                capability_url,
                opener,
                fetched_at,
            )
        )
        _ensure_document_budget(documents, fetched_at)

    for provider, pricing_url in sorted(pricing_candidates.values()):
        documents.append(
            _fetch_document(provider, "pricing", pricing_url, opener, fetched_at)
        )
        _ensure_document_budget(documents, fetched_at)

    catalog = _save_catalog_snapshot(profile_path, documents, fetched_at)
    catalog["route_matches"] = match_catalog_routes(routes, catalog["models"])
    return catalog


def describe_match(result, request_model_id):
    if result["status"] != "matched":
        return result["status"], None
    match = result["matches"][0]
    model = match["model"]
    if not model["identity_verified"]:
        return "identity_unverified", match
    return match["basis"], match


def catalog_missing_fields(model):
    missing = []
    fields = ["max_input_tokens"]
    if model.get("model_kind") == "generation":
        fields.extend(("context_window_tokens", "max_output_tokens"))
    if model.get("model_kind") == "embedding":
        fields.extend(("output_dimension_min", "output_dimension_max"))
    for field in fields:
        if model.get(field) is None:
            missing.append(field)
    if model.get("model_kind") == "generation":
        missing.append("tokenizer")
    return missing


def catalog_field_source(model, field=None):
    field_document = (
        model.get("field_source_documents", {}).get(field)
        if isinstance(model.get("field_source_documents"), dict)
        and isinstance(field, str)
        else None
    )
    reference = (
        field_document.get("url")
        if isinstance(field_document, dict)
        else None
    ) or model.get("source_document_url") or model.get("source_url")
    checked_at = (
        field_document.get("fetched_at")
        if isinstance(field_document, dict)
        else None
    ) or model.get("source_document_fetched_at") or (
        f"{model['checked_at']}T00:00:00+00:00"
    )
    return {
        "kind": (
            "model_card"
            if isinstance(field_document, dict)
            and field_document.get("kind") == "model_card"
            else "official_docs"
        ),
        "reference": reference,
        "checked_at": _checked_at(checked_at),
    }


def apply_catalog_entry(record, model):
    """Copy only verified capability values and preserve all existing values."""
    if not model.get("identity_verified"):
        raise OfficialModelCatalogError(
            "Public model identity has not been verified."
        )
    result = deepcopy(record)
    result.setdefault("max_input_tokens", None)
    result.setdefault("official_model_id", "")
    old_sources = result.get("field_sources", {})
    legacy_source = None
    if result.get("source_kind") != "unknown" and result.get("source_reference"):
        legacy_source = {
            "kind": result["source_kind"],
            "reference": result["source_reference"],
            "checked_at": result["source_checked_at"],
        }
    result["field_sources"] = {}
    for field, has_value in (
        ("tokenizer", bool(result.get("tokenizer_path"))),
        ("context_window_tokens", result.get("context_window_tokens") is not None),
        ("max_input_tokens", result.get("max_input_tokens") is not None),
        ("max_output_tokens", result.get("max_output_tokens") is not None),
    ):
        result["field_sources"][field] = (
            old_sources[field]
            if field in old_sources
            else (legacy_source if has_value else None)
        )
    official_id = model["model_id"]
    if result["official_model_id"] and result["official_model_id"] != official_id:
        raise OfficialModelCatalogError(
            "Existing official model mapping conflicts with the public catalog."
        )
    result["official_model_id"] = official_id
    source = catalog_field_source(model)
    effective_context = (
        result["context_window_tokens"]
        if result["context_window_tokens"] is not None
        else model.get("context_window_tokens")
    )
    for field in (
        "context_window_tokens",
        "max_input_tokens",
        "max_output_tokens",
    ):
        public_value = model.get(field)
        public_source = catalog_field_source(model, field)
        if (
            result.get(field) is None
            and isinstance(public_value, int)
            and not isinstance(public_value, bool)
            and public_value > 0
            and not (
                field == "max_output_tokens"
                and isinstance(effective_context, int)
                and public_value > effective_context
            )
        ):
            result[field] = public_value
            result["field_sources"][field] = deepcopy(public_source)
        elif (
            result.get(field) is not None
            and isinstance(result["field_sources"].get(field), dict)
            and result["field_sources"][field].get("kind")
            in {"official_docs", "model_card"}
            and result["field_sources"][field].get("reference")
            == public_source["reference"]
        ):
            result["field_sources"][field] = deepcopy(public_source)
    return result
