"""Create a content-free report from frozen synthetic development reviews."""

import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gemini_quality_calibration import (  # noqa: E402
    analyze_development_review_forms,
)
from utils import (  # noqa: E402
    open_regular_file,
    resolve_child_path,
    write_new_child_bytes_atomically,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
_MAX_FORM_BYTES = 2 * 1024 * 1024


def _is_reparse_point(path):
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _is_inside_repository(path):
    repository = REPO_ROOT.resolve(strict=True)
    try:
        return os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(path)),
            )
        ) == os.path.normcase(str(repository))
    except ValueError:
        return False


def _resolve_external_input(path_text):
    candidate = Path(path_text)
    if not candidate.is_absolute():
        raise ValueError("Reviewer form path must be absolute.")
    if _is_reparse_point(candidate):
        raise ValueError("Reviewer form cannot be linked.")
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise ValueError("Reviewer form is unavailable.") from exc
    if _is_inside_repository(resolved):
        raise ValueError("Reviewer forms must be outside the repository.")
    return resolved


def _read_external_input(path):
    try:
        with open_regular_file(path, binary=True) as stream:
            content = stream.read(_MAX_FORM_BYTES + 1)
    except (OSError, ValueError) as exc:
        raise ValueError("Reviewer form is not a readable regular file.") from exc
    if len(content) > _MAX_FORM_BYTES:
        raise ValueError("Reviewer form exceeds the size limit.")
    return content


def _resolve_external_new_output(path_text):
    candidate = Path(path_text)
    if not candidate.is_absolute() or not candidate.name:
        raise ValueError("Output path must be an absolute new file path.")
    if _is_reparse_point(candidate.parent) or not candidate.parent.is_dir():
        raise ValueError("Output parent must be an existing, non-linked directory.")
    try:
        parent = candidate.parent.resolve(strict=True)
        target = resolve_child_path(
            str(parent),
            candidate.name,
            allow_missing=True,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError("Output path is invalid.") from exc
    if target.exists() or _is_reparse_point(target):
        raise ValueError("Output file already exists or is linked.")
    if _is_inside_repository(target):
        raise ValueError("Output file must be outside the repository.")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Analyze frozen reviewer forms against the synthetic development "
            "answer key and write a content-free aggregate report."
        )
    )
    parser.add_argument(
        "--review-form",
        action="append",
        required=True,
        help="Absolute path to one external reviewer CSV; provide 2 to 10.",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Absolute path to a new external JSON report.",
    )
    args = parser.parse_args(argv)

    try:
        if not 2 <= len(args.review_form) <= 10:
            raise ValueError("Provide between two and ten reviewer forms.")
        input_paths = [
            _resolve_external_input(path_text)
            for path_text in args.review_form
        ]
        output_path = _resolve_external_new_output(args.output)
        if len(set(input_paths)) != len(input_paths):
            raise ValueError("Reviewer form paths must be distinct.")
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"Calibration input rejected ({type(exc).__name__}); no files read "
            "and no report written.",
            file=sys.stderr,
        )
        return 2

    print(
        "This reads only the synthetic development answer key. Confirm that "
        "reviewer forms are frozen and were collected without answer-key or "
        "cross-reviewer access. The report will omit review text and reviewer "
        "IDs and will not determine model quality or production eligibility."
    )
    try:
        confirmation = input(
            "Type ANALYZE DEVELOPMENT CALIBRATION to continue > "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        print("Calibration analysis cancelled; no report was written.")
        return 130
    if confirmation != "ANALYZE DEVELOPMENT CALIBRATION":
        print("Calibration analysis cancelled; no report was written.")
        return 130

    try:
        form_bytes = [_read_external_input(path) for path in input_paths]
        report = analyze_development_review_forms(form_bytes)
        payload = (
            json.dumps(
                report,
                ensure_ascii=True,
                allow_nan=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        ).encode("ascii")
        write_new_child_bytes_atomically(
            str(output_path.parent),
            output_path.name,
            payload,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"Calibration analysis failed ({type(exc).__name__}); no report "
            "was produced.",
            file=sys.stderr,
        )
        return 2

    print(
        "Development calibration report created: "
        f"{output_path}\n"
        f"Reviewers: {report['reviewer_count']}; "
        f"seeded defects: {report['seeded_item_count']}; "
        f"controls: {report['control_count']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
