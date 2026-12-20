"""Live engineering drills for Claude Certifications 30-Day Study Guide.

1) Strict Tool-Use JSON Schema Validator returning structured is_error feedback.
2) Prompt Caching Prefix-Order Simulator (static prefix first vs broken dynamic prefix).
"""
from __future__ import annotations

from dataclasses import dataclass


TOOL_SCHEMA: dict[str, dict[str, object]] = {
    "order_id": {"type": str, "required": True, "min_len": 4},
    "refund_usd": {"type": int, "required": True, "min": 1, "max": 500},
    "reason": {"type": str, "required": True, "enum": ("damaged", "late", "duplicate")},
}


def validate_tool_call(payload: dict[str, object]) -> dict[str, object]:
    errors: list[str] = []
    for field, rule in TOOL_SCHEMA.items():
        if rule.get("required") and field not in payload:
            errors.append(f"missing required field '{field}'")
            continue
        if field not in payload:
            continue
        val = payload[field]
        expected_type = rule["type"]
        if isinstance(val, bool) or not isinstance(val, expected_type):  # type: ignore[arg-type]
            errors.append(f"'{field}' must be {expected_type.__name__}, got {type(val).__name__}")  # type: ignore[attr-defined]
            continue
        if isinstance(val, str):
            if "min_len" in rule and len(val) < int(rule["min_len"]):
                errors.append(f"'{field}' length < {rule['min_len']}")
            if "enum" in rule and val not in rule["enum"]:  # type: ignore[operator]
                errors.append(f"'{field}' must be one of {rule['enum']}")
        if isinstance(val, int):
            if "min" in rule and val < int(rule["min"]):
                errors.append(f"'{field}' < {rule['min']}")
            if "max" in rule and val > int(rule["max"]):
                errors.append(f"'{field}' > {rule['max']}")
    if errors:
        return {"is_error": True, "retryable": True, "errors": errors}
    return {"is_error": False, "status": "VALIDATED", "order_id": payload["order_id"]}


@dataclass(frozen=True)
class CacheSimulation:
    layout: str
    turns: int
    total_input_units: float
    cache_hit_rate: float


def simulate_prompt_cache(
    static_tokens: int = 8000,
    dynamic_tokens: int = 500,
    turns: int = 10,
    static_first: bool = True,
) -> CacheSimulation:
    """Uses standard relative cost multipliers: base=1.0x, cache_write=1.25x, cache_read=0.10x."""
    total_units = 0.0
    hits = 0
    for turn in range(turns):
        if static_first:
            if turn == 0:
                total_units += static_tokens * 1.25 + dynamic_tokens * 1.0
            else:
                hits += 1
                total_units += static_tokens * 0.10 + dynamic_tokens * 1.0
        else:
            # Dynamic timestamp/nonce placed at index 0 invalidates prefix cache every turn
            total_units += (static_tokens + dynamic_tokens) * 1.0
    return CacheSimulation(
        layout="static_prefix_first" if static_first else "dynamic_prefix_broken",
        turns=turns,
        total_input_units=round(total_units, 1),
        cache_hit_rate=round(hits / max(1, turns - 1) * 100.0, 1),
    )


def main() -> None:
    cases = [
        {"order_id": "ORD-8821", "refund_usd": 45, "reason": "damaged"},
        {"order_id": "X1", "refund_usd": "45", "reason": "unknown"},
        {"order_id": "ORD-8822", "refund_usd": 9999, "reason": "late"},
    ]
    passed = 0
    blocked = 0
    for c in cases:
        res = validate_tool_call(c)
        if res["is_error"]:
            blocked += 1
        else:
            passed += 1
    print(f"[TOOL-SCHEMA] cases={len(cases)} valid={passed} blocked_with_retry_hint={blocked}")

    good = simulate_prompt_cache(static_first=True)
    bad = simulate_prompt_cache(static_first=False)
    savings = round((1.0 - good.total_input_units / bad.total_input_units) * 100.0, 1)
    print(
        f"[PROMPT-CACHE] turns={good.turns} static_first_units={good.total_input_units} "
        f"(hit_rate={good.cache_hit_rate}%) vs broken_prefix_units={bad.total_input_units} "
        f"(savings={savings}%)"
    )


if __name__ == "__main__":
    main()
