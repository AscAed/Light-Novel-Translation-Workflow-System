"""Export a development-only synthetic reviewer packet outside the repository."""

import argparse
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import resolve_child_path


REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "gemini_quality_calibration"
PACKET_SCHEMA = "translatorai.synthetic-translation-review-packet.v1"
EXPORT_SCHEMA = "translatorai.gemini-quality-review-export.v1"
REVIEWER_COLUMNS = (
    "case_id",
    "reviewer_id",
    "finding_type",
    "category",
    "severity",
    "source_anchor",
    "candidate_anchor",
    "rationale",
    "confidence",
    "adequacy_1_to_5",
    "fluency_1_to_5",
    "voice_1_to_5",
)
_FORBIDDEN_FIELDS = {
    "answer_key",
    "expected_finding",
    "severity",
    "category",
    "controls",
}


class ExportIncompleteError(OSError):
    def __init__(self, output_directory):
        super().__init__("Export directory may contain partial files.")
        self.output_directory = output_directory


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Development packet contains duplicate JSON keys.")
        result[key] = value
    return result


def _reject_gold_fields(value):
    if isinstance(value, dict):
        if _FORBIDDEN_FIELDS.intersection(value):
            raise ValueError("Development packet contains reviewer gold fields.")
        for nested in value.values():
            _reject_gold_fields(nested)
    elif isinstance(value, list):
        for nested in value:
            _reject_gold_fields(nested)


def _load_packet_and_form():
    packet_bytes = (FIXTURE_DIR / "development.packet.json").read_bytes()
    packet = json.loads(
        packet_bytes.decode("utf-8"),
        object_pairs_hook=_reject_duplicate_json_keys,
    )
    if (
        not isinstance(packet, dict)
        or packet.get("schema") != PACKET_SCHEMA
        or packet.get("split") != "development"
        or not isinstance(packet.get("packet_id"), str)
        or not packet["packet_id"]
        or not isinstance(packet.get("cases"), list)
        or not packet["cases"]
    ):
        raise ValueError("Development packet does not match the export contract.")
    _reject_gold_fields(packet)

    form_bytes = (FIXTURE_DIR / "reviewer-form.csv").read_bytes()
    rows = list(csv.reader(io.StringIO(form_bytes.decode("utf-8"), newline="")))
    if (
        len(rows) != 2
        or tuple(rows[0]) != REVIEWER_COLUMNS
        or len(rows[1]) != len(REVIEWER_COLUMNS)
        or any(rows[1])
    ):
        raise ValueError("Reviewer form is not the expected blank template.")
    return packet, packet_bytes, form_bytes


def _is_reparse_point(path):
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _resolve_new_external_directory(path_text):
    candidate = Path(path_text)
    if not candidate.is_absolute() or not candidate.name:
        raise ValueError("Output directory must be an absolute new path.")
    if _is_reparse_point(candidate.parent) or not candidate.parent.is_dir():
        raise ValueError("Output parent must be an existing, non-linked directory.")

    parent = candidate.parent.resolve(strict=True)
    target = resolve_child_path(str(parent), candidate.name, allow_missing=True)
    if target.exists() or _is_reparse_point(target):
        raise ValueError("Output directory already exists or is linked.")

    repository = REPO_ROOT.resolve(strict=True)
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(target)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("Output directory must be outside the repository.")
    return target


def export_development_packet(output_directory):
    packet, packet_bytes, form_bytes = _load_packet_and_form()
    target = _resolve_new_external_directory(str(output_directory))

    files = {
        "review-packet.json": packet_bytes,
        "reviewer-form.csv": form_bytes,
    }
    manifest = {
        "schema": EXPORT_SCHEMA,
        "split": "development",
        "packet_id": packet["packet_id"],
        "files": {
            name: {"sha256": hashlib.sha256(payload).hexdigest()}
            for name, payload in files.items()
        },
    }
    manifest_bytes = (
        json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True) + "\n"
    ).encode("ascii")

    target.mkdir()
    try:
        for name, payload in files.items():
            with (target / name).open("xb") as stream:
                stream.write(payload)
        with (target / "export-manifest.json").open("xb") as stream:
            stream.write(manifest_bytes)
    except OSError as exc:
        raise ExportIncompleteError(target) from exc
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Create a fresh external directory containing only the synthetic "
            "development reviewer packet, blank form, and hash manifest."
        )
    )
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)

    try:
        target = export_development_packet(args.output_dir)
    except ExportIncompleteError as exc:
        print(
            "Development packet export incomplete "
            f"({type(exc).__name__}); inspect this directory before retrying: "
            f"{exc.output_directory}.",
            file=sys.stderr,
        )
        return 2
    except (OSError, UnicodeError, ValueError) as exc:
        print(
            f"Development packet export failed ({type(exc).__name__}); "
            "no output was created.",
            file=sys.stderr,
        )
        return 2

    print(
        f"Development reviewer packet exported: {target}\n"
        "Only development materials were exported; no answer key or held-out "
        "packet was read or copied."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
