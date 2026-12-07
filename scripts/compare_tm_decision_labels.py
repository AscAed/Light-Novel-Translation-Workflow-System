"""Compare independent, content-free Gemini Decision label sidecars."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tm_decision_evaluation import (
    evaluate_human_label_agreement,
    reject_duplicate_json_keys,
)


_MAX_INPUT_BYTES = 10 * 1024 * 1024


def _is_reparse_point(path):
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _private_input_path(value):
    path = Path(value)
    if not path.is_absolute() or _is_reparse_point(path) or not path.is_file():
        raise ValueError("Label inputs must be absolute, regular private files.")
    repository_root = Path(__file__).resolve().parent.parent
    try:
        lexical_path = Path(os.path.abspath(path))
        resolved_path = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Label inputs must be outside the repository.") from exc
    normalized_root = os.path.normcase(str(repository_root))
    for candidate in (lexical_path, resolved_path):
        try:
            common_path = os.path.commonpath(
                (normalized_root, os.path.normcase(str(candidate)))
            )
        except ValueError:
            continue
        if common_path == normalized_root:
            raise ValueError("Label inputs must be outside the repository.")
    if path.stat().st_size > _MAX_INPUT_BYTES:
        raise ValueError("Label input exceeds the 10 MiB size limit.")
    return resolved_path


def _load_labels(path):
    payload = path.read_bytes()
    if len(payload) > _MAX_INPUT_BYTES:
        raise ValueError("Label input exceeds the 10 MiB size limit.")
    return json.loads(
        payload.decode("utf-8"),
        object_pairs_hook=reject_duplicate_json_keys,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Compare two independent local Decision label sidecars. "
            "Only aggregate agreement metrics are written to stdout."
        )
    )
    parser.add_argument("first_labels_json", help="First private score-label sidecar.")
    parser.add_argument("second_labels_json", help="Second private score-label sidecar.")
    args = parser.parse_args(argv)

    try:
        first_path = _private_input_path(args.first_labels_json)
        second_path = _private_input_path(args.second_labels_json)
        report = evaluate_human_label_agreement(
            _load_labels(first_path),
            _load_labels(second_path),
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(
            f"Label agreement failed ({type(exc).__name__}); no report was produced.",
            file=sys.stderr,
        )
        return 2

    print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
