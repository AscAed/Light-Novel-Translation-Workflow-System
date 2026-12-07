import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tokenizers import Tokenizer, models, pre_tokenizers

from knowledge_batching import (
    BatchBudgetError,
    BatchCountError,
    SourceParagraph,
    count_message_tokens,
    load_tokenizer_json,
    plan_paragraph_batches,
    validate_batch_budget,
)


class CharacterTokenizer:
    def encode(self, text):
        return SimpleNamespace(ids=list(text))

class CountingCharacterTokenizer(CharacterTokenizer):
    def __init__(self):
        self.encode_calls = 0

    def encode(self, text):
        self.encode_calls += 1
        return super().encode(text)


class TestKnowledgeBatching(unittest.TestCase):
    def test_loads_and_hashes_a_bounded_local_tokenizer_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tokenizer_path = Path(temp_dir) / "tokenizer.json"
            tokenizer = Tokenizer(
                models.WordLevel(
                    {"[UNK]": 0, "system": 1, "user": 2, "hello": 3},
                    unk_token="[UNK]",
                )
            )
            tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            tokenizer.save(str(tokenizer_path))

            loaded, digest = load_tokenizer_json(str(tokenizer_path))

            self.assertEqual(len(digest), 64)
            self.assertEqual(count_message_tokens(loaded, "system", "hello user"), 3)

    def test_loaded_tokenizer_ignores_serialized_truncation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tokenizer_path = Path(temp_dir) / "tokenizer.json"
            tokenizer = Tokenizer(
                models.WordLevel(
                    {"[UNK]": 0, "system": 1, "user": 2, "hello": 3},
                    unk_token="[UNK]",
                )
            )
            tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            tokenizer.enable_truncation(max_length=1)
            tokenizer.save(str(tokenizer_path))

            loaded, _ = load_tokenizer_json(str(tokenizer_path))

            self.assertEqual(len(loaded.encode("system user hello").ids), 3)
            self.assertEqual(count_message_tokens(loaded, "system", "hello user"), 3)

    def test_budget_reserves_output_safety_and_message_overhead(self):
        limit = validate_batch_budget(
            context_window_tokens=4096,
            max_output_tokens=1024,
            safety_margin_tokens=256,
            message_overhead_tokens=64,
        )

        self.assertEqual(limit, 2816)
        with self.assertRaises(BatchBudgetError):
            validate_batch_budget(
                context_window_tokens=100,
                max_output_tokens=80,
                safety_margin_tokens=20,
                message_overhead_tokens=1,
            )

    def test_budget_accepts_a_published_input_limit_without_total_context(self):
        limit = validate_batch_budget(
            max_input_tokens=1000,
            max_output_tokens=100,
            safety_margin_tokens=50,
            message_overhead_tokens=10,
        )

        self.assertEqual(limit, 950)

    def test_budget_uses_the_tightest_published_input_bound(self):
        limit = validate_batch_budget(
            context_window_tokens=1200,
            max_input_tokens=1000,
            max_output_tokens=100,
            safety_margin_tokens=50,
            message_overhead_tokens=10,
        )

        self.assertEqual(limit, 950)

    def test_budget_uses_context_when_rounded_context_is_below_input_limit(self):
        limit = validate_batch_budget(
            context_window_tokens=1_000_000,
            max_input_tokens=1_048_576,
            max_output_tokens=65_536,
            safety_margin_tokens=256,
            message_overhead_tokens=64,
        )

        self.assertEqual(limit, 934_208)

    def test_budget_requires_at_least_one_input_bound(self):
        with self.assertRaisesRegex(BatchBudgetError, "context window"):
            validate_batch_budget(
                max_output_tokens=100,
                safety_margin_tokens=50,
                message_overhead_tokens=10,
            )

    def test_paragraph_batches_cover_order_once_under_token_and_call_limits(self):
        paragraphs = [
            SourceParagraph(
                source_id=f"C0001P{index:05d}",
                filename="chapter.md",
                paragraph_index=index,
                text=letter * 700,
            )
            for index, letter in enumerate(("a", "b", "c"), start=1)
        ]
        batches = plan_paragraph_batches(
            paragraphs,
            tokenizer=CharacterTokenizer(),
            system_text="system",
            render_user_text=lambda rows: "|".join(
                f"{row.source_id}:{row.text}" for row in rows
            ),
            input_token_limit=1500,
            message_overhead_tokens=100,
            max_provider_calls=3,
        )

        source_ids = [
            paragraph.source_id
            for batch in batches
            for paragraph in batch["paragraphs"]
        ]
        self.assertEqual(source_ids, [row.source_id for row in paragraphs])
        self.assertEqual(len(batches), 3)
        self.assertTrue(all(batch["input_tokens"] <= 1500 for batch in batches))

    def test_paragraph_batches_respect_an_explicit_item_limit(self):
        paragraphs = [
            SourceParagraph(
                f"C0001P{index:05d}",
                "chapter.md",
                index,
                "x",
            )
            for index in range(1, 6)
        ]
        batches = plan_paragraph_batches(
            paragraphs,
            tokenizer=CharacterTokenizer(),
            system_text="system",
            render_user_text=lambda rows: "|".join(
                row.source_id for row in rows
            ),
            input_token_limit=1000,
            message_overhead_tokens=10,
            max_provider_calls=3,
            max_paragraphs_per_batch=2,
        )

        self.assertEqual(
            [len(batch["paragraphs"]) for batch in batches],
            [2, 2, 1],
        )
        self.assertEqual(
            [
                paragraph.source_id
                for batch in batches
                for paragraph in batch["paragraphs"]
            ],
            [paragraph.source_id for paragraph in paragraphs],
        )

    def test_paragraph_batches_reject_invalid_item_limits(self):
        paragraph = SourceParagraph(
            "C0001P00001",
            "chapter.md",
            1,
            "source",
        )
        for invalid_limit in (0, -1, True, 501):
            with self.subTest(invalid_limit=invalid_limit):
                with self.assertRaisesRegex(
                    BatchBudgetError,
                    "max_paragraphs_per_batch",
                ):
                    plan_paragraph_batches(
                        [paragraph],
                        tokenizer=CharacterTokenizer(),
                        system_text="system",
                        render_user_text=lambda rows: rows[0].source_id,
                        input_token_limit=1000,
                        message_overhead_tokens=10,
                        max_provider_calls=1,
                        max_paragraphs_per_batch=invalid_limit,
                    )

    def test_batch_boundary_search_tokenizes_logarithmic_prefixes(self):
        paragraphs = [
            SourceParagraph(
                f"C0001P{index:05d}",
                "chapter.md",
                index,
                "x",
            )
            for index in range(1, 1001)
        ]
        tokenizer = CountingCharacterTokenizer()
        render = lambda rows: "|".join(row.source_id for row in rows)
        batches = plan_paragraph_batches(
            paragraphs,
            tokenizer=tokenizer,
            system_text="system",
            render_user_text=render,
            input_token_limit=100000,
            message_overhead_tokens=10,
            max_provider_calls=2,
        )

        self.assertEqual(len(batches), 2)
        self.assertEqual(
            [len(batch["paragraphs"]) for batch in batches],
            [500, 500],
        )
        self.assertLessEqual(tokenizer.encode_calls, 50)
        for batch in batches:
            self.assertEqual(
                batch["input_tokens"],
                count_message_tokens(
                    tokenizer,
                    "system",
                    render(batch["paragraphs"]),
                )
                + 10,
            )

    def test_rejects_an_oversized_paragraph_and_excess_provider_calls(self):
        oversized = [
            SourceParagraph("C0001P00001", "chapter.md", 1, "x" * 1000)
        ]
        with self.assertRaises(BatchBudgetError):
            plan_paragraph_batches(
                oversized,
                tokenizer=CharacterTokenizer(),
                system_text="system",
                render_user_text=lambda rows: "|".join(row.text for row in rows),
                input_token_limit=100,
                message_overhead_tokens=10,
                max_provider_calls=1,
            )

        paragraphs = [
            SourceParagraph(f"C0001P{index:05d}", "chapter.md", index, "x" * 100)
            for index in range(1, 4)
        ]
        with self.assertRaises(BatchCountError):
            plan_paragraph_batches(
                paragraphs,
                tokenizer=CharacterTokenizer(),
                system_text="system",
                render_user_text=lambda rows: "|".join(row.text for row in rows),
                input_token_limit=150,
                message_overhead_tokens=10,
                max_provider_calls=1,
            )


if __name__ == "__main__":
    unittest.main()
