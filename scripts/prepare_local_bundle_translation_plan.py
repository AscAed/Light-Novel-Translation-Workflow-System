"""Create a provider-free translation plan bound to a verified local bundle."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from local_bundle_translation_plan import (  # noqa: E402
    build_local_bundle_translation_plan,
)
from translation_plan_approval import write_new_json  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Derive a provider-free translation mapping from a verified "
            "local v2 AI book bundle."
        )
    )
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--bundle-set", required=True)
    parser.add_argument("--human-root", required=True)
    parser.add_argument("--ai-root", required=True)
    parser.add_argument("--translation-root", required=True)
    parser.add_argument("--manifest", default="source_manifest.json")
    parser.add_argument(
        "--edition-manifest",
        default="source_editions_manifest.json",
    )
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    try:
        plan = build_local_bundle_translation_plan(
            source_root=args.source_root,
            catalog=args.catalog,
            checkpoint=args.checkpoint,
            bundle_set=args.bundle_set,
            human_root=args.human_root,
            ai_root=args.ai_root,
            translation_root=args.translation_root,
            manifest=args.manifest,
            edition_manifest=args.edition_manifest,
        )
        source_path = Path(args.source_root).resolve(strict=True)
        output_path = Path(args.output).resolve(strict=False)
        try:
            output_path.relative_to(source_path)
        except ValueError:
            pass
        else:
            raise ValueError("Translation plans must be stored outside SourceArchive.")
        plan["filesystem_writes"] = 1
        write_new_json(output_path, plan)
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
        print(
            f"ERROR: local bundle translation plan refused ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1

    print(
        json.dumps(
            {
                "status": plan["status"],
                "output": str(output_path),
                "work_id": plan["work_id"],
                "episode_count": plan["episode_count"],
                "verified_source_count": plan["verified_source_count"],
                "plan_sha256": plan["plan_sha256"],
                "network_requests": 0,
                "provider_calls": 0,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if plan["status"] == "ready_for_review" else 2


if __name__ == "__main__":
    raise SystemExit(main())
