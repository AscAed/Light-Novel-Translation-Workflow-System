"""Review raw, AI, and human editions locally without writing source text."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, TextIO

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from source_editions import read_verified_ai_edition_bytes  # noqa: E402
from translation_plan_approval import (  # noqa: E402
    create_plan_review_template,
    load_plan_review_context,
    load_translation_plan,
    verify_plan_review_template,
)
from utils import (  # noqa: E402
    open_regular_file,
    resolve_relative_path,
    write_bytes_atomically,
    write_new_child_bytes_atomically,
)


_MAX_REVIEW_TEXT_BYTES = 16 * 1024 * 1024
_DECISION_FIELDS = (
    ("mapping_decision", "话目映射"),
    ("ai_edition_decision", "AI 版完整性与可用性"),
    ("human_edition_decision", "人读版完整性与可读性"),
)
_DECISION_INPUTS = {
    "p": "pass",
    "f": "fail",
    "u": "pending",
    "k": "keep",
}


class ReviewPaused(Exception):
    pass


def _safe_display_text(value: str) -> str:
    return "".join(
        character
        if character in "\n\r\t"
        or unicodedata.category(character) not in {"Cc", "Cs"}
        else "\uFFFD"
        for character in value
    )


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _read_verified_raw_source(
    source_root: str,
    source_manifest: dict,
    ai_episode: dict,
) -> str:
    version_id = ai_episode.get("raw_source_version_id")
    expected_sha256 = ai_episode.get("raw_source_sha256")
    matches = [
        artifact
        for artifact in source_manifest.get("artifacts", [])
        if isinstance(artifact, dict)
        and artifact.get("version_id") == version_id
    ]
    if (
        len(matches) != 1
        or matches[0].get("kind") != "raw_source"
        or matches[0].get("content_sha256") != expected_sha256
        or not isinstance(matches[0].get("relative_path"), str)
    ):
        raise ValueError("Raw source artifact does not match the verified edition.")
    path = resolve_relative_path(source_root, matches[0]["relative_path"])
    with open_regular_file(path, binary=True) as stream:
        content = stream.read(_MAX_REVIEW_TEXT_BYTES + 1)
    if (
        len(content) > _MAX_REVIEW_TEXT_BYTES
        or hashlib.sha256(content).hexdigest() != expected_sha256
    ):
        raise ValueError("Raw source bytes differ from the verified edition.")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Raw source is not valid UTF-8.") from exc


def _read_verified_human_edition(
    human_root: str | Path,
    human_episode: dict,
) -> str:
    path = resolve_relative_path(
        str(human_root),
        human_episode["human_relative_path"],
    )
    with open_regular_file(path, binary=True) as stream:
        content = stream.read(_MAX_REVIEW_TEXT_BYTES + 1)
    if (
        len(content) > _MAX_REVIEW_TEXT_BYTES
        or hashlib.sha256(content).hexdigest()
        != human_episode["output_sha256"]
    ):
        raise ValueError("Human edition bytes differ from the verified index.")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Human edition is not valid UTF-8.") from exc


def _read_verified_episode_texts(
    plan: dict,
    context: dict,
    human_index_path: str | Path,
    episode: dict,
) -> tuple[str, str, str]:
    ai_episode = context["ai_edition"]["episodes_by_id"].get(
        episode["episode_id"]
    )
    human_episode = next(
        (
            item
            for item in context["human_index"]["episodes"]
            if item.get("episode_id") == episode["episode_id"]
        ),
        None,
    )
    if not isinstance(ai_episode, dict) or not isinstance(human_episode, dict):
        raise ValueError("Review episode is missing from a verified edition index.")

    raw_text = _read_verified_raw_source(
        plan["source_root"],
        context["ai_edition"]["source_manifest"],
        ai_episode,
    )
    source_edition = plan["source_edition"]
    ai_bytes = read_verified_ai_edition_bytes(
        source_edition["index_root"],
        ai_episode["ai_relative_path"],
        ai_episode["output_sha256"],
        max_bytes=_MAX_REVIEW_TEXT_BYTES,
    )
    try:
        ai_text = ai_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("AI edition is not valid UTF-8.") from exc
    human_text = _read_verified_human_edition(
        Path(human_index_path).parent,
        human_episode,
    )
    return raw_text, ai_text, human_text


def _canonical_review_bytes(review: dict) -> bytes:
    return (
        json.dumps(
            review,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


@contextmanager
def _review_write_lock(path: Path):
    lock_root = Path(tempfile.gettempdir()) / "translatorai-review-locks"
    lock_root.mkdir(parents=True, exist_ok=True)
    if _is_reparse_point(lock_root):
        raise ValueError("Review lock directory must not be a link.")

    identity = os.path.normcase(str(path.resolve(strict=True)))
    lock_name = hashlib.sha256(identity.encode("utf-8")).hexdigest() + ".lock"
    lock_path = lock_root / lock_name
    flags = (
        os.O_CREAT
        | os.O_RDWR
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    descriptor = os.open(lock_path, flags, 0o600)
    try:
        if (
            _is_reparse_point(lock_path)
            or not stat.S_ISREG(os.fstat(descriptor).st_mode)
        ):
            raise ValueError("Review lock must be a regular file.")
        stream = os.fdopen(descriptor, "r+b")
        descriptor = -1
    finally:
        if descriptor >= 0:
            os.close(descriptor)

    with stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(
                    stream.fileno(),
                    msvcrt.LK_NBLCK,
                    1,
                )
            else:
                import fcntl

                fcntl.flock(
                    stream.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )
        except OSError as exc:
            raise ValueError(
                "Working review is being updated by another process."
            ) from exc
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(
                    stream.fileno(),
                    msvcrt.LK_UNLCK,
                    1,
                )
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _prepare_working_review(
    *,
    plan: dict,
    template: dict,
    template_path: Path,
    human_index_path: str | Path,
    working_review_path: Path,
) -> tuple[dict, str]:
    if working_review_path == template_path:
        raise ValueError("Working review must not overwrite its source template.")
    source_root = Path(plan["source_root"]).resolve(strict=True)
    try:
        working_review_path.relative_to(source_root)
    except ValueError:
        pass
    else:
        raise ValueError("Working review must be stored outside SourceArchive.")

    working_review_path.parent.mkdir(parents=True, exist_ok=True)
    if working_review_path.exists() or working_review_path.is_symlink():
        review, digest = verify_plan_review_template(
            working_review_path,
            plan,
            human_index_path,
            require_complete=False,
        )
        return review, digest

    write_new_child_bytes_atomically(
        str(working_review_path.parent),
        working_review_path.name,
        _canonical_review_bytes(template),
    )
    verified, digest = verify_plan_review_template(
        working_review_path,
        plan,
        human_index_path,
        require_complete=False,
    )
    return verified, digest


def _persist_review(
    path: Path,
    review: dict,
    previous_sha256: str,
) -> str:
    if _is_reparse_point(path) or not path.is_file():
        raise ValueError("Working review file changed during the review.")
    with _review_write_lock(path):
        if _is_reparse_point(path) or not path.is_file():
            raise ValueError("Working review file changed during the review.")
        with open_regular_file(path, binary=True) as stream:
            current_sha256 = hashlib.sha256(stream.read()).hexdigest()
        if current_sha256 != previous_sha256:
            raise ValueError("Working review changed in another process.")
        payload = _canonical_review_bytes(review)
        write_bytes_atomically(str(path), payload)
    return hashlib.sha256(payload).hexdigest()


def _prompt_decision(
    *,
    field: str,
    label: str,
    current: str,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> str:
    output.write(
        f"{label}: 当前={current}; "
        "[p=通过, f=发现问题, u=保留待审, k=不变, q=保存并退出] > "
    )
    output.flush()
    answer = input_fn("").strip().casefold()
    if answer == "q":
        raise ReviewPaused
    decision = _DECISION_INPUTS.get(answer)
    if decision is None:
        raise ValueError(f"Review input for {field} is invalid.")
    return current if decision == "keep" else decision


def _prompt_failure_note(
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
    prompt: str,
) -> str:
    output.write(prompt)
    output.flush()
    note = input_fn("").strip()
    if (
        not note
        or len(note) > 4096
        or any(ord(character) < 32 for character in note)
    ):
        raise ValueError("Review failure note is invalid.")
    return note


def _render_episode(
    episode: dict,
    texts: tuple[str, str, str],
    *,
    index: int,
    total: int,
    output: TextIO,
) -> None:
    raw_text, ai_text, human_text = texts
    output.write(
        f"\n{'=' * 72}\n"
        f"[{index}/{total}] {episode['episode_id']} - "
        f"{_safe_display_text(episode['title'])}\n"
        f"位置：{episode['position']}  "
        f"AI 来源：{episode['source_input_file']}\n"
        f"译文目标：{episode['translation_file']}  TM：{episode['tm_key']}\n"
        f"{'=' * 72}\n"
    )
    for label, value in (
        ("原始来源", raw_text),
        ("AI 清洗版", ai_text),
        ("人读清洗版", human_text),
    ):
        output.write(f"\n--- {label} ---\n")
        output.write(_safe_display_text(value))
        if not value.endswith("\n"):
            output.write("\n")
    output.flush()


def review_translation_plan_content(
    *,
    plan_path: str | Path,
    template_path: str | Path,
    human_index_path: str | Path,
    working_review_path: str | Path,
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
) -> dict:
    plan_path = Path(plan_path).resolve(strict=True)
    template_path = Path(template_path).resolve(strict=True)
    human_index_path = Path(human_index_path).resolve(strict=True)
    working_path = Path(working_review_path)
    if _is_reparse_point(working_path):
        raise ValueError("Working review must not be a link.")
    working_path = working_path.resolve(strict=False)

    plan = load_translation_plan(plan_path)
    expected_template = create_plan_review_template(plan, human_index_path)
    template, _ = verify_plan_review_template(
        template_path,
        plan,
        human_index_path,
        require_complete=False,
    )
    if template != expected_template:
        raise ValueError("Review template does not match the current plan.")
    context = load_plan_review_context(plan, human_index_path)
    review, review_sha256 = _prepare_working_review(
        plan=plan,
        template=expected_template,
        template_path=template_path,
        human_index_path=human_index_path,
        working_review_path=working_path,
    )

    fields = [field for field, _ in _DECISION_FIELDS]
    completed = False
    try:
        for index, review_episode in enumerate(review["episodes"], start=1):
            plan_episode = next(
                item
                for item in plan["episodes"]
                if item["episode_id"] == review_episode["episode_id"]
            )
            texts = _read_verified_episode_texts(
                plan,
                context,
                human_index_path,
                plan_episode,
            )
            _render_episode(
                plan_episode,
                texts,
                index=index,
                total=len(review["episodes"]),
                output=output,
            )
            for field, label in _DECISION_FIELDS:
                decision = _prompt_decision(
                    field=field,
                    label=label,
                    current=review_episode[field],
                    input_fn=input_fn,
                    output=output,
                )
                if decision != review_episode[field]:
                    review_episode[field] = decision
                    if decision == "fail":
                        note = _prompt_failure_note(
                            input_fn=input_fn,
                            output=output,
                            prompt=(
                                "请用自己的话记录不超过 4096 字符的简短原因，"
                                "不要粘贴正文 > "
                            ),
                        )
                        review_episode["notes"] = note
                    review_sha256 = _persist_review(
                        working_path,
                        review,
                        review_sha256,
                    )
            if any(review_episode[field] == "fail" for field in fields):
                if not review_episode["notes"]:
                    note = _prompt_failure_note(
                        input_fn=input_fn,
                        output=output,
                        prompt=(
                            "请记录该话审阅发现（不超过 4096 字符），"
                            "不要粘贴正文 > "
                        ),
                    )
                    review_episode["notes"] = note
                    review_sha256 = _persist_review(
                        working_path,
                        review,
                        review_sha256,
                    )
        completed = True
    except ReviewPaused:
        completed = False

    verified_review, final_sha256 = verify_plan_review_template(
        working_path,
        plan,
        human_index_path,
        require_complete=False,
    )
    decisions = {
        field: sum(
            item[field] == "pass" for item in verified_review["episodes"]
        )
        for field in fields
    }
    all_pass = all(
        decisions[field] == len(verified_review["episodes"])
        for field in fields
    ) and all(item["issues"] == [] for item in verified_review["episodes"])
    if completed and all_pass:
        verify_plan_review_template(
            working_path,
            plan,
            human_index_path,
            require_complete=True,
        )
        result_status = "full_content_review_complete"
    else:
        result_status = "review_incomplete"

    result = {
        "status": result_status,
        "episode_count": len(verified_review["episodes"]),
        "decision_counts": decisions,
        "working_review": str(working_path),
        "review_sha256": final_sha256,
        "approval_created": False,
        "provider_calls": 0,
        "network_requests": 0,
        "source_text_persisted": False,
    }
    output.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    output.flush()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Review raw, AI, and human chapter editions locally; "
            "save decisions without creating an approval receipt."
        )
    )
    parser.add_argument("--plan", required=True)
    parser.add_argument("--template", required=True)
    parser.add_argument("--human-index", required=True)
    parser.add_argument("--working-review", required=True)
    args = parser.parse_args(argv)
    try:
        result = review_translation_plan_content(
            plan_path=args.plan,
            template_path=args.template,
            human_index_path=args.human_index,
            working_review_path=args.working_review,
        )
    except (EOFError, KeyboardInterrupt, ReviewPaused):
        print(
            "Review paused; saved decisions remain in the working review."
        )
        return 130
    except (OSError, UnicodeError, ValueError, KeyError, RecursionError) as exc:
        print(
            f"Translation plan content review refused ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 2
    return 0 if result["status"] in {
        "full_content_review_complete",
        "review_incomplete",
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
