"""Token-budgeted, evidence-preserving knowledge extraction batches."""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from utils import open_regular_file


_MAX_TOKENIZER_BYTES = 64 * 1024 * 1024
_MAX_PARAGRAPHS_PER_BATCH = 500
_MAX_PROVIDER_CALLS = 100
SYNTHESIS_BATCH_POLICY_VERSION = "candidate-cap-v1"
_SYNTHESIS_CANDIDATE_TOKENS_PER_OUTPUT_RESERVE = 512
_MIN_SYNTHESIS_CANDIDATES_PER_BATCH = 1
_MAX_SYNTHESIS_CANDIDATES_PER_BATCH = 32


class TokenizerArtifactError(ValueError):
    pass


class BatchBudgetError(ValueError):
    pass


class BatchCountError(ValueError):
    pass


def synthesis_candidate_batch_limit(
    max_output_tokens: int,
    *,
    retry_unknown_synthesis: bool = False,
) -> int:
    if (
        isinstance(max_output_tokens, bool)
        or not isinstance(max_output_tokens, int)
        or max_output_tokens < 1
        or not isinstance(retry_unknown_synthesis, bool)
    ):
        raise BatchBudgetError("Synthesis output batch limits are invalid.")
    base_limit = max(
        _MIN_SYNTHESIS_CANDIDATES_PER_BATCH,
        min(
            _MAX_SYNTHESIS_CANDIDATES_PER_BATCH,
            max_output_tokens // _SYNTHESIS_CANDIDATE_TOKENS_PER_OUTPUT_RESERVE,
        ),
    )
    if retry_unknown_synthesis:
        return max(1, base_limit // 2)
    return base_limit


@dataclass(frozen=True)
class SourceParagraph:
    source_id: str
    filename: str
    paragraph_index: int
    text: str

    def to_prompt_record(self) -> dict:
        return asdict(self)

    def to_evidence_record(self) -> dict:
        return {
            "source_id": self.source_id,
            "filename": self.filename,
            "paragraph_index": self.paragraph_index,
            "text_sha256": hashlib.sha256(self.text.encode("utf-8")).hexdigest(),
        }


def load_tokenizer_json(path: str):
    tokenizer_path = Path(path)
    if tokenizer_path.is_symlink() or not tokenizer_path.is_file():
        raise TokenizerArtifactError(
            "Tokenizer JSON must be an existing regular file."
        )
    try:
        with open_regular_file(tokenizer_path, binary=True) as stream:
            tokenizer_bytes = stream.read(_MAX_TOKENIZER_BYTES + 1)
    except OSError as exc:
        raise TokenizerArtifactError("Tokenizer JSON could not be read.") from exc
    if len(tokenizer_bytes) > _MAX_TOKENIZER_BYTES:
        raise TokenizerArtifactError("Tokenizer JSON exceeds the size limit.")
    try:
        tokenizer_text = tokenizer_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise TokenizerArtifactError("Tokenizer JSON must be UTF-8.") from exc

    try:
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_str(tokenizer_text)
        tokenizer.no_truncation()
    except Exception as exc:
        raise TokenizerArtifactError(
            "Tokenizer JSON is not supported by the installed tokenizers package."
        ) from exc
    return tokenizer, hashlib.sha256(tokenizer_bytes).hexdigest()


def count_message_tokens(tokenizer, system_text: str, user_text: str) -> int:
    try:
        system_count = len(tokenizer.encode(system_text).ids)
        user_count = len(tokenizer.encode(user_text).ids)
    except (AttributeError, TypeError, ValueError) as exc:
        raise BatchBudgetError("Tokenizer could not count request text.") from exc
    if system_count < 0 or user_count < 0:
        raise BatchBudgetError("Tokenizer returned an invalid token count.")
    return system_count + user_count


def render_batch_records(paragraphs: list[SourceParagraph]) -> str:
    return json.dumps(
        [paragraph.to_prompt_record() for paragraph in paragraphs],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def plan_paragraph_batches(
    paragraphs: list[SourceParagraph],
    *,
    tokenizer,
    system_text: str,
    render_user_text,
    input_token_limit: int,
    message_overhead_tokens: int,
    max_provider_calls: int,
    max_paragraphs_per_batch: int | None = None,
) -> list[dict]:
    if not paragraphs:
        raise BatchBudgetError("Full-book extraction has no non-empty paragraphs.")
    if max_paragraphs_per_batch is None:
        max_paragraphs_per_batch = _MAX_PARAGRAPHS_PER_BATCH
    elif (
        isinstance(max_paragraphs_per_batch, bool)
        or not isinstance(max_paragraphs_per_batch, int)
        or max_paragraphs_per_batch < 1
        or max_paragraphs_per_batch > _MAX_PARAGRAPHS_PER_BATCH
    ):
        raise BatchBudgetError(
            "max_paragraphs_per_batch must be between 1 and "
            f"{_MAX_PARAGRAPHS_PER_BATCH}."
        )
    for name, value in (
        ("input_token_limit", input_token_limit),
        ("message_overhead_tokens", message_overhead_tokens),
        ("max_provider_calls", max_provider_calls),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise BatchBudgetError(f"{name} must be a positive integer.")
    if max_provider_calls > _MAX_PROVIDER_CALLS:
        raise BatchCountError(
            f"Full-book extraction is limited to {_MAX_PROVIDER_CALLS} provider calls."
        )

    batches = []

    def request_size(candidate):
        user_text = render_user_text(candidate)
        request_tokens = (
            count_message_tokens(tokenizer, system_text, user_text)
            + message_overhead_tokens
        )
        return user_text, request_tokens

    offset = 0
    while offset < len(paragraphs):
        max_batch_size = min(
            max_paragraphs_per_batch,
            len(paragraphs) - offset,
        )
        best_size = 1
        best_paragraphs = paragraphs[offset : offset + best_size]
        best_user_text, best_tokens = request_size(best_paragraphs)
        if best_tokens > input_token_limit:
            raise BatchBudgetError(
                "A source paragraph exceeds the configured per-request token budget."
            )

        # Probe complete prefixes logarithmically; verify the chosen full prompt
        # with the tokenizer before adding it to the immutable batch plan.
        lower = best_size
        upper = max_batch_size + 1
        while lower + 1 < upper:
            candidate_size = (lower + upper) // 2
            candidate_paragraphs = paragraphs[
                offset : offset + candidate_size
            ]
            candidate_user_text, candidate_tokens = request_size(
                candidate_paragraphs
            )
            if candidate_tokens <= input_token_limit:
                lower = candidate_size
                best_size = candidate_size
                best_paragraphs = candidate_paragraphs
                best_user_text = candidate_user_text
                best_tokens = candidate_tokens
            else:
                upper = candidate_size

        batches.append(
            {
                "paragraphs": best_paragraphs,
                "user_text": best_user_text,
                "input_tokens": best_tokens,
            }
        )
        offset += best_size
        if offset < len(paragraphs) and len(batches) >= max_provider_calls:
            raise BatchCountError(
                "Full-book extraction exceeds the configured provider-call limit."
            )

    if len(batches) > max_provider_calls:
        raise BatchCountError(
            "Full-book extraction exceeds the configured provider-call limit."
        )
    return batches


def validate_batch_budget(
    *,
    context_window_tokens: int | None = None,
    max_input_tokens: int | None = None,
    max_output_tokens: int,
    safety_margin_tokens: int,
    message_overhead_tokens: int,
) -> int:
    for name, value in (
        ("context_window_tokens", context_window_tokens),
        ("max_input_tokens", max_input_tokens),
    ):
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int) or value < 1
        ):
            raise BatchBudgetError(f"{name} must be a positive integer.")
    for name, value in (
        ("max_output_tokens", max_output_tokens),
        ("safety_margin_tokens", safety_margin_tokens),
        ("message_overhead_tokens", message_overhead_tokens),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise BatchBudgetError(f"{name} must be a positive integer.")
    input_limits = []
    if context_window_tokens is not None:
        input_limits.append(
            context_window_tokens - max_output_tokens - safety_margin_tokens
        )
    if max_input_tokens is not None:
        input_limits.append(max_input_tokens - safety_margin_tokens)
    if not input_limits:
        raise BatchBudgetError(
            "A verified context window or maximum input limit is required."
        )
    input_limit = min(input_limits)
    if input_limit < 1:
        raise BatchBudgetError(
            "Model limits cannot contain the input, output reserve, and safety margin."
        )
    return input_limit
