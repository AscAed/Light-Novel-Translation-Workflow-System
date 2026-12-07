"""Operator-declared request-cost estimates for bounded knowledge extraction."""

from decimal import Decimal, InvalidOperation
import math
import re


_MAX_PROVIDER_CALLS = 100
_MAX_TOKEN_LIMIT = 1_000_000_000
_MILLION = Decimal(1_000_000)
_COST_UNIT = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,15}\Z")


def normalize_cost_unit(value) -> str:
    if not isinstance(value, str):
        raise ValueError("cost_unit must be a short ASCII unit name.")
    unit = value.strip()
    if not _COST_UNIT.fullmatch(unit):
        raise ValueError("cost_unit must be a short ASCII unit name.")
    return unit.upper()


def _decimal_amount(value, name: str, *, allow_zero: bool) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a finite non-negative number.") from exc
    if (
        not amount.is_finite()
        or amount < 0
        or (not allow_zero and amount == 0)
        or not math.isfinite(float(amount))
    ):
        qualifier = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{name} must be a finite {qualifier} number.")
    return amount


def _positive_integer(value, name: str, *, maximum: int) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 1 <= value <= maximum
    ):
        raise ValueError(f"{name} must be between 1 and {maximum}.")
    return value


def estimate_knowledge_cost_budget(
    *,
    cost_unit,
    input_price_per_million_tokens,
    output_price_per_million_tokens,
    max_estimated_cost,
    max_input_tokens_per_request,
    max_output_tokens_per_request,
    max_provider_calls,
) -> dict:
    """Estimate spend if every allowed call uses its configured token limits."""
    input_limit = _positive_integer(
        max_input_tokens_per_request,
        "max_input_tokens_per_request",
        maximum=_MAX_TOKEN_LIMIT,
    )
    output_limit = _positive_integer(
        max_output_tokens_per_request,
        "max_output_tokens_per_request",
        maximum=_MAX_TOKEN_LIMIT,
    )
    call_limit = _positive_integer(
        max_provider_calls,
        "max_provider_calls",
        maximum=_MAX_PROVIDER_CALLS,
    )
    normalized_cost_unit = normalize_cost_unit(cost_unit)
    input_price = _decimal_amount(
        input_price_per_million_tokens,
        "input_price_per_million_tokens",
        allow_zero=True,
    )
    output_price = _decimal_amount(
        output_price_per_million_tokens,
        "output_price_per_million_tokens",
        allow_zero=True,
    )
    cost_limit = (
        None
        if max_estimated_cost is None
        else _decimal_amount(
            max_estimated_cost,
            "max_estimated_cost",
            allow_zero=False,
        )
    )
    reserved_input_tokens = input_limit * call_limit
    reserved_output_tokens = output_limit * call_limit
    input_cost = Decimal(reserved_input_tokens) * input_price / _MILLION
    output_cost = Decimal(reserved_output_tokens) * output_price / _MILLION
    estimate = input_cost + output_cost
    if not estimate.is_finite() or not math.isfinite(float(estimate)):
        raise ValueError("Knowledge extraction cost estimate is not finite.")
    if cost_limit is not None and estimate > cost_limit:
        raise ValueError(
            "Knowledge request-limit cost estimate exceeds the "
            "declared cost budget."
        )

    return {
        "cost_unit": normalized_cost_unit,
        "input_price_per_million_tokens": float(input_price),
        "output_price_per_million_tokens": float(output_price),
        "max_estimated_cost": (
            None if cost_limit is None else float(cost_limit)
        ),
        "reserved_input_tokens": reserved_input_tokens,
        "reserved_output_tokens": reserved_output_tokens,
        "estimated_input_cost": float(input_cost),
        "estimated_output_cost": float(output_cost),
        "estimated_cost_at_request_limits": float(estimate),
        "estimate_basis": (
            "operator_declared_rates_times_max_request_tokens_and_max_provider_calls"
        ),
        "provider_cost_cap_enforced": False,
    }
