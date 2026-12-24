from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import api_outbound_permit

try:
    import api_route_qualification
except ModuleNotFoundError as error:
    if error.name != "api_route_qualification":
        raise
    api_route_qualification = None

from outbound_content_safety import (
    ContentSafetyReviewRequired,
    require_outbound_content_safety,
)

OutboundPermitBinding = api_outbound_permit.OutboundPermitBinding


NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


def _binding(*, now: datetime = NOW) -> OutboundPermitBinding:
    return OutboundPermitBinding(
        intent_id="run-001-translation-ep01",
        run_id="run-001",
        bundle_sha256="1" * 64,
        approval_sha256="2" * 64,
        policy_sha256="3" * 64,
        profile_sha256="4" * 64,
        provider_id="provider-test",
        endpoint="https://provider.invalid/v1/responses",
        protocol="openai-responses",
        model="model-test",
        grant_categories=("source_text", "translation_text"),
        operation="translation_request",
        payload_sha256=hashlib.sha256(b'{"text":"synthetic-only"}').hexdigest(),
        expires_at=now + timedelta(minutes=5),
    )


def _receipt(binding: OutboundPermitBinding, *, now: datetime = NOW) -> dict:
    return {
        "schema": "translatorai.api-route-qualification-receipt.v3",
        "status": "qualified",
        "qualified_at_utc": now.isoformat(),
        "expires_at_utc": (now + timedelta(days=1)).isoformat(),
        "policy_sha256": binding.policy_sha256,
        "route": {
            "provider_id": binding.provider_id,
            "endpoint": binding.endpoint,
            "protocol": binding.protocol,
            "model": binding.model,
            "profile_sha256": binding.profile_sha256,
            "grant_categories": sorted(binding.grant_categories),
        },
        "qualification": {
            "report_schema": "translatorai.api-l2-route-qualification-report.v3",
            "report_sha256": "a" * 64,
            "taxonomy_sha256": "b" * 64,
            "evaluation_config_sha256": "c" * 64,
            "independence_audit_sha256": "e" * 64,
            "held_out_results_sha256": "d" * 64,
        },
    }


def _write_receipt(path: Path, receipt: dict) -> Path:
    path.write_text(
        json.dumps(receipt, ensure_ascii=True, sort_keys=True),
        encoding="utf-8",
    )
    return path


def _prerequisites(
    binding: OutboundPermitBinding,
    receipt_path: Path,
) -> api_outbound_permit.OutboundPermitPrerequisites:
    return api_outbound_permit.OutboundPermitPrerequisites(
        verified_run_id=binding.run_id,
        verified_bundle_sha256=binding.bundle_sha256,
        verified_approval_sha256=binding.approval_sha256,
        verified_policy_sha256=binding.policy_sha256,
        active_profile_sha256=binding.profile_sha256,
        active_grant_categories=binding.grant_categories,
        route_qualification_receipt_path=receipt_path,
    )


class RouteQualificationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(
            api_route_qualification,
            "the route qualification receipt loader is not implemented",
        )
        self.assertTrue(
            hasattr(api_outbound_permit, "issue_production_api_outbound_permit"),
            "the prerequisite validating permit issuer is not implemented",
        )
        self.assertTrue(
            hasattr(api_outbound_permit, "OutboundPermitPrerequisites"),
            "the permit prerequisite contract is not implemented",
        )
        self.assertTrue(
            hasattr(api_outbound_permit, "OutboundPermitPrerequisiteError"),
            "the prerequisite denial type is not implemented",
        )

    def test_v3_receipt_loads_for_its_exact_route_and_policy(self):
        binding = _binding()
        with tempfile.TemporaryDirectory() as temporary:
            path = _write_receipt(
                Path(temporary) / "route-receipt.json",
                _receipt(binding),
            )

            loaded = api_route_qualification.load_route_qualification_receipt(
                path,
                expected_route={
                    "provider_id": binding.provider_id,
                    "endpoint": binding.endpoint,
                    "protocol": binding.protocol,
                    "model": binding.model,
                    "profile_sha256": binding.profile_sha256,
                    "grant_categories": binding.grant_categories,
                },
                expected_policy_sha256=binding.policy_sha256,
                now=NOW,
            )

        self.assertEqual(
            loaded["schema"],
            "translatorai.api-route-qualification-receipt.v3",
        )
        self.assertEqual(loaded["status"], "qualified")

    def test_receipt_rejects_unknown_version_and_development_report(self):
        binding = _binding()
        for path_name, field, value in (
            ("unknown-version", "schema", "translatorai.api-route-qualification-receipt.v4"),
            ("unqualified", "status", "needs_review"),
            (
                "development-report",
                "report_schema",
                "translatorai.synthetic-api-l2-report.development.v4",
            ),
        ):
            with self.subTest(case=path_name), tempfile.TemporaryDirectory() as temporary:
                receipt = _receipt(binding)
                if field == "report_schema":
                    receipt["qualification"][field] = value
                else:
                    receipt[field] = value
                path = _write_receipt(Path(temporary) / "receipt.json", receipt)

                with self.assertRaises(
                    api_route_qualification.RouteQualificationReceiptError
                ):
                    api_route_qualification.load_route_qualification_receipt(
                        path,
                        expected_route={
                            "provider_id": binding.provider_id,
                            "endpoint": binding.endpoint,
                            "protocol": binding.protocol,
                            "model": binding.model,
                            "profile_sha256": binding.profile_sha256,
                            "grant_categories": binding.grant_categories,
                        },
                        expected_policy_sha256=binding.policy_sha256,
                        now=NOW,
                    )

    def test_receipt_rejects_duplicate_keys_and_unknown_fields(self):
        binding = _binding()
        expected_route = {
            "provider_id": binding.provider_id,
            "endpoint": binding.endpoint,
            "protocol": binding.protocol,
            "model": binding.model,
            "profile_sha256": binding.profile_sha256,
            "grant_categories": binding.grant_categories,
        }
        with tempfile.TemporaryDirectory() as temporary:
            duplicate_path = Path(temporary) / "duplicate.json"
            duplicate_path.write_text(
                '{"schema":"translatorai.api-route-qualification-receipt.v1",'
                '"schema":"translatorai.api-route-qualification-receipt.v1"}',
                encoding="utf-8",
            )
            with self.assertRaises(
                api_route_qualification.RouteQualificationReceiptError
            ):
                api_route_qualification.load_route_qualification_receipt(
                    duplicate_path,
                    expected_route=expected_route,
                    expected_policy_sha256=binding.policy_sha256,
                    now=NOW,
                )

            unknown = _receipt(binding)
            unknown["extra"] = True
            unknown_path = _write_receipt(Path(temporary) / "unknown.json", unknown)
            with self.assertRaises(
                api_route_qualification.RouteQualificationReceiptError
            ):
                api_route_qualification.load_route_qualification_receipt(
                    unknown_path,
                    expected_route=expected_route,
                    expected_policy_sha256=binding.policy_sha256,
                    now=NOW,
                )

    def test_receipt_rejects_route_policy_and_expiry_drift(self):
        binding = _binding()
        expected_route = {
            "provider_id": binding.provider_id,
            "endpoint": binding.endpoint,
            "protocol": binding.protocol,
            "model": binding.model,
            "profile_sha256": binding.profile_sha256,
            "grant_categories": binding.grant_categories,
        }
        variants = (
            ("provider", lambda value: value["route"].update(provider_id="other")),
            ("profile", lambda value: value["route"].update(profile_sha256="5" * 64)),
            ("policy", lambda value: value.update(policy_sha256="6" * 64)),
            (
                "expired",
                lambda value: value.update(
                    expires_at_utc=(NOW - timedelta(seconds=1)).isoformat()
                ),
            ),
            (
                "future-qualified",
                lambda value: value.update(
                    qualified_at_utc=(NOW + timedelta(seconds=1)).isoformat()
                ),
            ),
        )
        with tempfile.TemporaryDirectory() as temporary:
            for name, mutate in variants:
                with self.subTest(case=name):
                    receipt = _receipt(binding)
                    mutate(receipt)
                    path = _write_receipt(
                        Path(temporary) / f"{name}.json",
                        receipt,
                    )
                    with self.assertRaises(
                        api_route_qualification.RouteQualificationReceiptError
                    ):
                        api_route_qualification.load_route_qualification_receipt(
                            path,
                            expected_route=expected_route,
                            expected_policy_sha256=binding.policy_sha256,
                            now=NOW,
                        )

    def test_issuer_denies_each_missing_prerequisite_before_writing_intent(self):
        binding = _binding()
        missing_fields = (
            "verified_run_id",
            "verified_bundle_sha256",
            "verified_approval_sha256",
            "verified_policy_sha256",
            "active_profile_sha256",
            "active_grant_categories",
            "route_qualification_receipt_path",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt_path = _write_receipt(
                root / "route-receipt.json",
                _receipt(binding),
            )
            complete = _prerequisites(binding, receipt_path)
            intent_root = root / "intents"
            for field in missing_fields:
                with self.subTest(field=field):
                    incomplete = replace(complete, **{field: None})
                    with self.assertRaises(
                        api_outbound_permit.OutboundPermitPrerequisiteError
                    ):
                        api_outbound_permit.issue_production_api_outbound_permit(
                            binding,
                            prerequisites=incomplete,
                            intent_ledger=intent_root,
                            now=NOW,
                        )
                    self.assertEqual(list(intent_root.glob("*.json")), [])

    def test_issuer_denies_mismatched_evidence_before_writing_intent(self):
        binding = _binding()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt_path = _write_receipt(
                root / "route-receipt.json",
                _receipt(binding),
            )
            complete = _prerequisites(binding, receipt_path)
            variants = (
                replace(complete, verified_run_id="other-run"),
                replace(complete, verified_bundle_sha256="5" * 64),
                replace(complete, verified_approval_sha256="6" * 64),
                replace(complete, active_profile_sha256="7" * 64),
                replace(
                    complete,
                    active_grant_categories=("translation_text",),
                ),
            )
            intent_root = root / "intents"
            for evidence in variants:
                with self.subTest(evidence=evidence):
                    with self.assertRaises(
                        api_outbound_permit.OutboundPermitPrerequisiteError
                    ):
                        api_outbound_permit.issue_production_api_outbound_permit(
                            binding,
                            prerequisites=evidence,
                            intent_ledger=intent_root,
                            now=NOW,
                        )
                    self.assertEqual(list(intent_root.glob("*.json")), [])

    def test_issuer_rejects_stale_receipt_before_writing_intent(self):
        binding = _binding()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stale_receipt = _receipt(binding)
            stale_receipt["route"]["protocol"] = "openai-compatible-chat"
            receipt_path = _write_receipt(
                root / "route-receipt.json",
                stale_receipt,
            )

            with self.assertRaises(
                api_outbound_permit.OutboundPermitPrerequisiteError
            ):
                api_outbound_permit.issue_production_api_outbound_permit(
                    binding,
                    prerequisites=_prerequisites(binding, receipt_path),
                    intent_ledger=root / "intents",
                    now=NOW,
                )

            self.assertEqual(list((root / "intents").glob("*.json")), [])

    def test_issuer_matches_grants_as_a_canonical_category_set(self):
        binding = replace(
            _binding(),
            grant_categories=("translation_text", "source_text"),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt_path = _write_receipt(
                root / "route-receipt.json",
                _receipt(binding),
            )
            permit = api_outbound_permit.issue_production_api_outbound_permit(
                binding,
                prerequisites=_prerequisites(binding, receipt_path),
                intent_ledger=root / "intents",
                now=NOW,
            )

        self.assertEqual(permit.binding.grant_categories, binding.grant_categories)

    def test_issuer_creates_intent_only_after_strict_receipt_validation(self):
        binding = _binding()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipt_path = _write_receipt(
                root / "route-receipt.json",
                _receipt(binding),
            )
            permit = api_outbound_permit.issue_production_api_outbound_permit(
                binding,
                prerequisites=_prerequisites(binding, receipt_path),
                intent_ledger=root / "intents",
                now=NOW,
            )

            self.assertEqual(permit.binding, binding)
            self.assertEqual(len(list((root / "intents").glob("*.json"))), 1)
            with patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT": "",
                    "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK": "",
                },
            ):
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_content_safety(
                        "synthetic-only",
                        operation="translation_request",
                    )


if __name__ == "__main__":
    unittest.main()
