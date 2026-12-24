"""Run a small, synthetic API L2 packet calibration through the held-out runner."""

from __future__ import annotations

import argparse
import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api_l2_held_out import _validate_config, canonical_sha256
from api_l2_held_out_runner import (
    HeldOutRunnerError,
    _validate_generation_specs,
    _validate_timeout,
    generate_held_out_api_packet,
    run_held_out_api_adjudication,
    run_held_out_api_reviewer,
)
from api_pool_runtime import load_saved_provider_environment
from api_pool_store import default_profile_path, get_profile_digest


DEFAULT_PLAN = [
    {
        "unit_id": "calibration_lantern",
        "premise": (
            "A courier in a floating night market repairs a paper lantern "
            "before dawn while hiding a family promise."
        ),
        "case_ids": ["calibration_lantern_clean", "calibration_lantern_minor"],
        "case_targets": [
            {"case_id": "calibration_lantern_clean", "findings": []},
            {
                "case_id": "calibration_lantern_minor",
                "findings": [
                    {
                        "code": "terminology.inconsistent_or_wrong",
                        "severity": "minor",
                    }
                ],
            },
        ],
    },
    {
        "unit_id": "calibration_tide",
        "premise": (
            "A coastal clockmaker follows a tide schedule to return a "
            "borrowed brass key before the harbor bell rings."
        ),
        "case_ids": ["calibration_tide_clean", "calibration_tide_major"],
        "case_targets": [
            {"case_id": "calibration_tide_clean", "findings": []},
            {
                "case_id": "calibration_tide_major",
                "findings": [
                    {
                        "code": "continuity.context_conflict",
                        "severity": "major",
                    }
                ],
            },
        ],
    },
]


def _read_json(path: Path, label: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"{label} could not be read.") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"{label} must be a JSON object.")
    return value


def _load_config(path: Path) -> tuple[dict, str]:
    config = _read_json(path, "Evaluation config")
    try:
        normalized, config_sha256, _ = _validate_config(config)
    except Exception as exc:
        raise RuntimeError("Evaluation config failed strict validation.") from exc
    return normalized, config_sha256


def _write_create_only(path: Path, value: dict) -> None:
    serialized = (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise RuntimeError(f"Refusing to overwrite changed {path.name}.")
        return
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(serialized)


@contextmanager
def _runtime_environment(profile_path: Path):
    base_environment = dict(os.environ)
    environment = load_saved_provider_environment(
        path=profile_path,
        base_environment=base_environment,
    )
    if environment is None:
        raise RuntimeError("The saved API Pool profile was not found.")
    environment["TRANSLATORAI_API_PROFILE_SHA256"] = get_profile_digest(
        path=profile_path
    )
    with patch.dict(os.environ, environment, clear=True):
        yield


async def _run(args, config: dict) -> dict:
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    packet_path = output_dir / "calibration.packet.json"
    key_path = output_dir / "calibration.answer-key.json"
    results_path = output_dir / "calibration.reviewer-results.json"
    ledger_path = output_dir / "intent-ledger"
    packet_id = args.packet_id

    packet = await generate_held_out_api_packet(
        packet_id,
        DEFAULT_PLAN,
        config,
        packet_path,
        intent_ledger=ledger_path,
        timeout=args.timeout,
    )
    key = await run_held_out_api_adjudication(
        packet,
        config,
        key_path,
        intent_ledger=ledger_path,
        timeout=args.timeout,
    )
    results = await run_held_out_api_reviewer(
        packet,
        config,
        results_path,
        intent_ledger=ledger_path,
        timeout=args.timeout,
    )
    summary = {
        "schema": "translatorai.api-l2-calibration-summary.v1",
        "packet_id": packet_id,
        "packet_sha256": canonical_sha256(packet),
        "key_sha256": canonical_sha256(key),
        "reviewer_results_sha256": canonical_sha256(results),
        "case_count": len(packet["cases"]),
        "unit_count": len(
            {case["unit_id"] for case in packet["cases"]}
        ),
        "output_files": {
            "packet": str(packet_path),
            "key": str(key_path),
            "reviewer_results": str(results_path),
            "intent_ledger": str(ledger_path),
        },
    }
    _write_create_only(output_dir / "calibration-summary.json", summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Validate or run a small synthetic API L2 calibration. "
            "External calls require --send."
        )
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("scratch/api-l2/api-l2-evaluation-config-20261223.json"),
    )
    parser.add_argument("--profile", type=Path, default=default_profile_path())
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--packet-id")
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument(
        "--resume-existing",
        action="store_true",
        help="resume an existing output directory after a prior explicit send",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="allow the four-stage calibration to call the configured API routes",
    )
    args = parser.parse_args(argv)

    if args.resume_existing and not args.send:
        print("status=failed")
        print("error_type=HeldOutRunnerError")
        print("error_stage=send_preflight")
        return 2

    config, config_sha256 = _load_config(args.config.resolve())
    if not args.send:
        print(f"config_sha256={config_sha256}")
        print("status=validated_only")
        print("send_required=true")
        return 0

    try:
        if args.output_dir is None or not args.packet_id:
            raise HeldOutRunnerError(
                "Sending requires an explicit packet ID and output directory."
            )
        _validate_generation_specs(args.packet_id, DEFAULT_PLAN)
        _validate_timeout(args.timeout)
        output_dir = args.output_dir.resolve()
        if args.resume_existing:
            if not output_dir.is_dir():
                raise HeldOutRunnerError(
                    "Resume requires an existing output directory."
                )
        else:
            try:
                output_dir.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                raise HeldOutRunnerError(
                    "A new send requires a fresh output directory; "
                    "use --resume-existing only to recover that batch."
                ) from None
        args.output_dir = output_dir
    except (HeldOutRunnerError, OSError):
        print("status=failed")
        print("error_type=HeldOutRunnerError")
        print("error_stage=send_preflight")
        return 2

    try:
        with _runtime_environment(args.profile.resolve()):
            summary = asyncio.run(_run(args, config))
    except HeldOutRunnerError as exc:
        print(f"status=failed")
        print(f"error_type={type(exc).__name__}")
        print(f"error_stage={str(exc).split(':', 1)[0]}")
        return 2
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"status=failed")
        print(f"error_type={type(exc).__name__}")
        print(f"error_stage={str(exc).split(':', 1)[0]}")
        return 2

    print(f"config_sha256={config_sha256}")
    print(f"packet_sha256={summary['packet_sha256']}")
    print(f"key_sha256={summary['key_sha256']}")
    print(f"reviewer_results_sha256={summary['reviewer_results_sha256']}")
    print(f"case_count={summary['case_count']}")
    print(f"unit_count={summary['unit_count']}")
    print("status=completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
