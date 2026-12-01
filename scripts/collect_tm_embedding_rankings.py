"""Capture paired rankings from two current, human-reviewed TM snapshots."""

from contextlib import contextmanager
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api_pool_store import default_profile_path
from api_pool_runtime import (
    ProfileActivationCancelled,
    _managed_environment_keys,
    load_saved_embedding_environment,
)
from embedding_provider import (
    embedding_identity_for_vector,
    generate_embeddings,
    validate_embedding_request,
)
from tm_embedding_evaluation import reject_duplicate_json_keys
from tm_embedding_trial import (
    EmbeddingTrialInputError,
    EmbeddingTrialStateError,
    execute_trial,
    freeze_development,
    load_indexes,
    load_input,
    resolve_unknown_request,
    summarize_trial,
    validate_paths,
    write_candidate_map,
)
from utils import open_regular_file
from utils import parse_provider_data_policy


_MAX_SOURCE_MAP_BYTES = 10 * 1024 * 1024


def _load_source_input_map(path):
    if path is None:
        return None
    try:
        with open_regular_file(path, binary=True) as stream:
            raw = stream.read(_MAX_SOURCE_MAP_BYTES + 1)
        if len(raw) > _MAX_SOURCE_MAP_BYTES:
            raise EmbeddingTrialInputError(
                "Source input map exceeds the 10 MiB limit."
            )
        parsed = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except EmbeddingTrialInputError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise EmbeddingTrialInputError(
            "Source input map could not be read as unique-key UTF-8 JSON."
        ) from exc
    if not isinstance(parsed, dict) or any(
        not isinstance(key, str) or not isinstance(value, dict)
        for key, value in parsed.items()
    ):
        raise EmbeddingTrialInputError("Source input map is invalid.")
    return parsed


@contextmanager
def _activate_managed_environment(environment):
    managed = _managed_environment_keys(environment)
    previous = {key: os.environ.get(key) for key in managed}
    try:
        for key in managed:
            os.environ.pop(key, None)
        for key in managed:
            if key in environment:
                os.environ[key] = environment[key]
        yield
    finally:
        for key in managed:
            os.environ.pop(key, None)
        for key, value in previous.items():
            if value is not None:
                os.environ[key] = value


def _profile_path(value):
    path = Path(value) if value is not None else default_profile_path()
    try:
        with open_regular_file(path, binary=True):
            pass
        resolved = path.resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise EmbeddingTrialInputError(
            "Embedding API profile must be an existing regular, non-linked file."
        ) from exc
    repository = Path(__file__).resolve().parents[1]
    try:
        inside_repository = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(resolved)),
            )
        ) == os.path.normcase(str(repository))
    except ValueError:
        inside_repository = False
    if inside_repository:
        raise EmbeddingTrialInputError(
            "Embedding API profile must be outside the repository."
        )
    return resolved


def _query_binding(environment, index, *, label):
    with _activate_managed_environment(environment):
        policy = parse_provider_data_policy(
            os.environ.get("PROVIDER_DATA_POLICY", "{}")
        )
        config = validate_embedding_request(
            input_role="query",
            provider_data_policy=policy,
            require_api_key=False,
            resolve_api_key=False,
        )
        try:
            identity = embedding_identity_for_vector(
                [0.0] * index["identity"]["dimensions"],
                config=config,
            )
        except (KeyError, TypeError, ValueError, RuntimeError) as exc:
            raise EmbeddingTrialInputError(
                f"{label.capitalize()} Embedding profile is incompatible."
            ) from exc
        if identity != index["identity"]:
            raise EmbeddingTrialInputError(
                f"{label.capitalize()} Embedding profile identity does not match "
                "its reviewed index."
            )
        validate_embedding_request(
            input_role="query",
            provider_data_policy=policy,
            require_api_key=True,
        )

    def generate_query(
        query,
        *,
        api_timeout,
        provider_data_policy,
    ):
        del provider_data_policy
        with _activate_managed_environment(environment):
            profile_policy = parse_provider_data_policy(
                os.environ.get("PROVIDER_DATA_POLICY", "{}")
            )
            vectors, response_identity = generate_embeddings(
                [query],
                input_role="query",
                batch_size=1,
                api_timeout=api_timeout,
                provider_data_policy=profile_policy,
                require_api_key=True,
            )
        if len(vectors) != 1 or response_identity != identity:
            raise EmbeddingTrialStateError(
                f"{label.capitalize()} Embedding response identity changed."
            )
        return vectors[0], response_identity

    return generate_query


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Capture content-free paired rankings from two current reviewed "
            "translation-memory snapshots."
        )
    )
    parser.add_argument("query_json", help="Private single-split query JSON.")
    parser.add_argument("baseline_index", help="Current reviewed baseline TM snapshot.")
    parser.add_argument("candidate_index", help="Current reviewed candidate TM snapshot.")
    parser.add_argument(
        "output_directory",
        help="Existing private directory outside the repository.",
    )
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--translation-root", required=True)
    parser.add_argument(
        "--manifest",
        required=True,
        help="Source manifest path relative to --source-root.",
    )
    parser.add_argument("--source-input-root")
    parser.add_argument("--source-input-map")
    parser.add_argument(
        "--baseline-profile",
        help="Saved API profile containing the baseline Embedding binding.",
    )
    parser.add_argument(
        "--candidate-profile",
        help="Saved API profile containing the candidate Embedding binding.",
    )
    parser.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Embedding request timeout in seconds.",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--send",
        action="store_true",
        help="Send query text to the saved embedding provider after confirmation.",
    )
    action.add_argument(
        "--freeze-development",
        action="store_true",
        help="Freeze completed development rankings before held-out capture.",
    )
    action.add_argument(
        "--resolve-unknown",
        metavar="QUERY_ID",
        help="Resolve a query whose embedding request completion is unknown.",
    )
    parser.add_argument(
        "--resolution",
        choices=("confirmed_not_sent", "record_as_error"),
    )
    args = parser.parse_args(argv)

    try:
        input_path, baseline_path, candidate_path, output = validate_paths(
            args.query_json,
            args.baseline_index,
            args.candidate_index,
            args.output_directory,
        )
        trial, input_sha256 = load_input(input_path, split=args.split)
        source_input_map = _load_source_input_map(args.source_input_map)
        baseline, candidate = load_indexes(
            baseline_path,
            candidate_path,
            args.source_root,
            args.translation_root,
            args.manifest,
            source_input_root=args.source_input_root,
            source_input_map=source_input_map,
        )
        summary = summarize_trial(trial, baseline, candidate)

        if args.resolve_unknown is not None:
            if args.resolution is None:
                raise EmbeddingTrialInputError(
                    "--resolve-unknown requires --resolution."
                )
            if args.resolution == "confirmed_not_sent":
                expected = "CONFIRM NOT SENT"
                prompt = (
                    "Only continue after every configured recipient confirms "
                    "this query was not received; for two profiles, both "
                    "must confirm. Type CONFIRM NOT SENT > "
                )
            else:
                expected = "RECORD ERROR"
                prompt = (
                    "This permanently records the query as a failed capture "
                    "without retry. Type RECORD ERROR > "
                )
            if input(prompt).strip() != expected:
                print("Resolution cancelled; capture state was not changed.")
                return 130
            action_name = resolve_unknown_request(
                trial,
                input_sha256,
                baseline,
                candidate,
                output,
                args.resolve_unknown,
                args.resolution,
            )
            print(
                json.dumps(
                    {
                        "action": action_name,
                        "dataset_id": summary["dataset_id"],
                        "split": summary["split"],
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                )
            )
            return 0
        if args.resolution is not None:
            raise EmbeddingTrialInputError(
                "--resolution requires --resolve-unknown."
            )

        if args.freeze_development:
            result_path = freeze_development(
                trial,
                input_sha256,
                baseline,
                candidate,
                output,
            )
            print(
                json.dumps(
                    {
                        "action": "development_frozen",
                        "dataset_id": summary["dataset_id"],
                        "split": summary["split"],
                        "result_file": result_path.name,
                        "query_count": summary["query_count"],
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                )
            )
            return 0

        print(json.dumps(summary, ensure_ascii=True, sort_keys=True))
        if not args.send:
            print("Dry run only; no saved profile or credentials were read.")
            return 0

        print(
            f"Up to {summary['query_count']} query texts will be sent to the "
            "baseline and candidate Embedding profiles, up to two requests "
            "per uncaptured query. If both indexes use the same profile and "
            "identity, one request is shared. TM pair text is not sent. Cost "
            "is not estimated; existing checkpoints are skipped."
        )
        if input("Type SEND to continue > ").strip() != "SEND":
            print("Capture cancelled; no profile or credentials were read.")
            return 130

        baseline_profile = _profile_path(args.baseline_profile)
        candidate_profile = _profile_path(args.candidate_profile)
        baseline_environment = load_saved_embedding_environment(
            input_fn=input,
            path=baseline_profile,
        )
        if baseline_environment is None:
            raise EmbeddingTrialStateError(
                "No baseline API profile is available for embedding capture."
            )
        same_profile = os.path.normcase(str(baseline_profile)) == os.path.normcase(
            str(candidate_profile)
        )
        candidate_environment = (
            baseline_environment
            if same_profile
            else load_saved_embedding_environment(
                input_fn=input,
                path=candidate_profile,
            )
        )
        if candidate_environment is None:
            raise EmbeddingTrialStateError(
                "No candidate API profile is available for embedding capture."
            )
        baseline_generator = _query_binding(
            baseline_environment,
            baseline,
            label="baseline",
        )
        candidate_generator = (
            baseline_generator
            if same_profile
            else _query_binding(
                candidate_environment,
                candidate,
                label="candidate",
            )
        )
        map_path = write_candidate_map(
            trial,
            baseline,
            candidate,
            output,
        )
        result_path = execute_trial(
            trial,
            input_sha256,
            baseline,
            candidate,
            output,
            baseline_embedding_generator=baseline_generator,
            candidate_embedding_generator=candidate_generator,
            api_timeout=args.timeout,
        )
        print(
            json.dumps(
                {
                    "action": "rankings_captured",
                    "dataset_id": summary["dataset_id"],
                    "split": summary["split"],
                    "candidate_map_file": map_path.name,
                    "result_file": result_path.name,
                    "query_count": summary["query_count"],
                },
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        return 0
    except EmbeddingTrialInputError as exc:
        print(f"Embedding ranking input rejected: {exc}", file=sys.stderr)
        return 2
    except EmbeddingTrialStateError as exc:
        print(f"Embedding ranking stopped safely: {exc}", file=sys.stderr)
        return 2
    except ProfileActivationCancelled:
        print("Profile activation cancelled; no embedding request was sent.")
        return 130
    except KeyboardInterrupt:
        print(
            "Capture interrupted. Any query with an unresolved send intent "
            "will not be sent again automatically.",
            file=sys.stderr,
        )
        return 130
    except (OSError, PermissionError, RuntimeError, ValueError) as exc:
        print(
            f"Embedding ranking stopped ({type(exc).__name__}); "
            "sensitive content was not included.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
