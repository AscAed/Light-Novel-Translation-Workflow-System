"""Build a local, create-only API L2 evaluation config from the saved profile."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api_l2_held_out import canonical_sha256
from api_l2_taxonomy import FINDING_TARGETS
from api_l2_held_out_runner import build_frozen_evaluation_config
from api_pool_runtime import load_saved_provider_configuration_environment
from api_pool_store import default_profile_path, get_profile_digest


DEFAULT_SAMPLE_PLAN = {
    "unit_definition": "independent_story_premise_cluster_v1",
    "counting_rule": "one_story_premise_cluster_per_unit",
    "min_independent_units": {
        "severe": 59,
        "major": 29,
        "minor": 9,
        "clean": 59,
    },
    "min_independent_units_by_finding_code": {
        code: 1 for code in sorted(FINDING_TARGETS)
    },
}
DEFAULT_QUALIFICATION_RULES = {
    "confidence_method": "one_sided_exact_binomial_95",
    "severity_recall_lower_bounds": {
        "severe": 0.95,
        "major": 0.90,
        "minor": 0.70,
    },
    "clean_false_positive_upper_bound": 0.05,
    "require_zero_missing_results": True,
    "require_zero_abstained_results": True,
    "require_zero_verdict_mismatches": True,
}


@contextmanager
def _saved_profile_environment(profile_path: Path):
    environment = load_saved_provider_configuration_environment(
        path=profile_path,
        base_environment={},
    )
    if environment is None:
        raise RuntimeError("The saved API Pool profile was not found.")
    # The credential-free loader intentionally omits this binding. Re-add only
    # the profile digest required for route drift detection; never load a key.
    environment["TRANSLATORAI_API_PROFILE_SHA256"] = get_profile_digest(
        path=profile_path
    )
    with patch.dict(os.environ, environment, clear=True):
        yield


def _write_create_only(path: Path, config: dict) -> str:
    serialized = json.dumps(
        config,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        if existing != serialized:
            raise RuntimeError(
                "The existing evaluation config differs; refusing to overwrite."
            )
    else:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(serialized)
    return canonical_sha256(config)


def build_config(
    *,
    profile_path: Path,
    output_path: Path,
    config_id: str = "api-l2-evaluation-config-20261223",
) -> tuple[dict, str]:
    with _saved_profile_environment(profile_path):
        config = build_frozen_evaluation_config(
            DEFAULT_SAMPLE_PLAN,
            DEFAULT_QUALIFICATION_RULES,
            config_id=config_id,
        )
    config_sha256 = _write_create_only(output_path, config)
    return config, config_sha256


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build a credential-free local API L2 config snapshot from the "
            "saved API Pool profile."
        )
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=default_profile_path(),
        help="saved API Pool profile path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("scratch/api-l2/api-l2-evaluation-config-20261223.json"),
        help="create-only local output path",
    )
    parser.add_argument(
        "--config-id",
        default="api-l2-evaluation-config-20261223",
        help="stable ID bound into the route-specific configuration",
    )
    args = parser.parse_args()

    config, config_sha256 = build_config(
        profile_path=args.profile,
        output_path=args.output,
        config_id=args.config_id,
    )
    stages = config["stages"]
    print(f"config_path={args.output}")
    print(f"config_sha256={config_sha256}")
    print(f"generation_provider={stages['generation']['route']['provider_id']}")
    print(f"generation_protocol={stages['generation']['route']['protocol']}")
    print(f"reviewer_provider={stages['reviewer']['route']['provider_id']}")
    print(f"reviewer_protocol={stages['reviewer']['route']['protocol']}")
    print(
        "generation_grants="
        + ",".join(stages["generation"]["route"]["grant_categories"])
    )
    print(
        "reviewer_grants="
        + ",".join(stages["reviewer"]["route"]["grant_categories"])
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
