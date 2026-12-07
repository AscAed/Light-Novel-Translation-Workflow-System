import unittest

from knowledge_cost_budget import estimate_knowledge_cost_budget


class KnowledgeCostBudgetTests(unittest.TestCase):
    def test_estimate_uses_every_call_at_declared_request_limits(self):
        estimate = estimate_knowledge_cost_budget(
            cost_unit="usd",
            input_price_per_million_tokens=0.5,
            output_price_per_million_tokens=2,
            max_estimated_cost=1,
            max_input_tokens_per_request=100_000,
            max_output_tokens_per_request=10_000,
            max_provider_calls=4,
        )

        self.assertEqual(estimate["cost_unit"], "USD")
        self.assertEqual(estimate["reserved_input_tokens"], 400_000)
        self.assertEqual(estimate["reserved_output_tokens"], 40_000)
        self.assertEqual(estimate["estimated_input_cost"], 0.2)
        self.assertEqual(estimate["estimated_output_cost"], 0.08)
        self.assertEqual(estimate["estimated_cost_at_request_limits"], 0.28)
        self.assertFalse(estimate["provider_cost_cap_enforced"])

    def test_estimate_rejects_budget_overrun_before_execution(self):
        with self.assertRaisesRegex(ValueError, "exceeds the declared cost budget"):
            estimate_knowledge_cost_budget(
                cost_unit="USD",
                input_price_per_million_tokens=1,
                output_price_per_million_tokens=1,
                max_estimated_cost=0.1,
                max_input_tokens_per_request=100_000,
                max_output_tokens_per_request=10_000,
                max_provider_calls=1,
            )

    def test_estimate_without_local_cost_cap_keeps_cost_estimate(self):
        estimate = estimate_knowledge_cost_budget(
            cost_unit="USD",
            input_price_per_million_tokens=2,
            output_price_per_million_tokens=4,
            max_estimated_cost=None,
            max_input_tokens_per_request=1_000,
            max_output_tokens_per_request=500,
            max_provider_calls=4,
        )

        self.assertEqual(estimate["estimated_input_cost"], 0.008)
        self.assertEqual(estimate["estimated_output_cost"], 0.008)
        self.assertEqual(estimate["estimated_cost_at_request_limits"], 0.016)
        self.assertIsNone(estimate["max_estimated_cost"])
        self.assertFalse(estimate["provider_cost_cap_enforced"])

    def test_zero_declared_prices_are_valid_but_budget_must_be_positive(self):
        estimate = estimate_knowledge_cost_budget(
            cost_unit="CNY",
            input_price_per_million_tokens=0,
            output_price_per_million_tokens=0,
            max_estimated_cost=0.01,
            max_input_tokens_per_request=100,
            max_output_tokens_per_request=10,
            max_provider_calls=1,
        )
        self.assertEqual(estimate["estimated_cost_at_request_limits"], 0)
        with self.assertRaisesRegex(ValueError, "max_estimated_cost"):
            estimate_knowledge_cost_budget(
                cost_unit="CNY",
                input_price_per_million_tokens=0,
                output_price_per_million_tokens=0,
                max_estimated_cost=0,
                max_input_tokens_per_request=100,
                max_output_tokens_per_request=10,
                max_provider_calls=1,
            )

    def test_rejects_invalid_limits_rates_and_non_finite_values(self):
        arguments = {
            "cost_unit": "USD",
            "input_price_per_million_tokens": 1,
            "output_price_per_million_tokens": 1,
            "max_estimated_cost": 1,
            "max_input_tokens_per_request": 100,
            "max_output_tokens_per_request": 10,
            "max_provider_calls": 1,
        }
        for name, value in (
            ("max_provider_calls", True),
            ("max_provider_calls", 101),
            ("max_input_tokens_per_request", 0),
            ("max_output_tokens_per_request", 1.5),
            ("input_price_per_million_tokens", float("nan")),
            ("output_price_per_million_tokens", float("inf")),
            ("max_estimated_cost", True),
            ("cost_unit", ""),
            ("cost_unit", "美元"),
            ("cost_unit", "USD / CNY"),
        ):
            with self.subTest(name=name, value=value):
                invalid = dict(arguments)
                invalid[name] = value
                with self.assertRaises(ValueError):
                    estimate_knowledge_cost_budget(**invalid)

    def test_cost_unit_is_part_of_the_estimate_identity(self):
        usd = estimate_knowledge_cost_budget(
            cost_unit="USD",
            input_price_per_million_tokens=0,
            output_price_per_million_tokens=0,
            max_estimated_cost=1,
            max_input_tokens_per_request=100,
            max_output_tokens_per_request=10,
            max_provider_calls=1,
        )
        cny = estimate_knowledge_cost_budget(
            cost_unit="CNY",
            input_price_per_million_tokens=0,
            output_price_per_million_tokens=0,
            max_estimated_cost=1,
            max_input_tokens_per_request=100,
            max_output_tokens_per_request=10,
            max_provider_calls=1,
        )
        self.assertNotEqual(usd, cny)


if __name__ == "__main__":
    unittest.main()
