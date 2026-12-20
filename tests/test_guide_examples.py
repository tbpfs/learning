"""Unit tests for the 4 standalone interview guide live Python benchmarks."""
from __future__ import annotations

import unittest

from examples.guide_ai_bug_repro import benchmark_tenant_cache, run_toctou_race
from examples.guide_claude_tool_eval import simulate_prompt_cache, validate_tool_call
from examples.guide_rag_agent_bench import DeterministicAgentRunner, benchmark_acl_rag
from examples.guide_swe_dsa_bench import (
    benchmark_all,
    longest_unique_bruteforce,
    longest_unique_sliding_window,
    window_max_monotonic_deque,
    window_max_naive,
)


class TestGuideExamples(unittest.TestCase):
    def test_acl_rag_prefilter_vs_postfilter(self) -> None:
        res = benchmark_acl_rag(n_docs=2000, top_k=3)
        self.assertEqual(res["post_hits"], 0)
        self.assertEqual(res["pre_hits"], 3)
        self.assertGreater(res["allowed_pool"], 0)

    def test_agent_fsm_idempotency_and_breaker(self) -> None:
        runner = DeterministicAgentRunner(max_steps=4, max_tokens=3000)
        out = runner.run_plan([
            ("k1", 49, 600),
            ("k1", 49, 550),
            ("k1", 49, 550),
            ("k2", 99, 600),
            ("k3", 29, 600),
        ])
        self.assertEqual(out["side_effects"], 2)
        self.assertEqual(out["cached_replays"], 2)
        self.assertEqual(out["stop_reason"], "MAX_STEPS_CIRCUIT_OPEN")

    def test_tenant_cache_and_toctou_lock(self) -> None:
        c = benchmark_tenant_cache(n_orders=2000)
        self.assertGreater(c["leaky_wrong_prices"], 0)
        self.assertEqual(c["safe_db_calls"], 50)
        self.assertEqual(c["safe_mismatches"], 0)

        safe = run_toctou_race(use_lock=True, initial_stock=10, n_threads=20)
        self.assertEqual(safe["approved"], 10)
        self.assertEqual(safe["final_stock"], 0)
        self.assertEqual(safe["oversold"], 0)

    def test_swe_dsa_benchmarks_match(self) -> None:
        sample = [3, 1, 2, 1, 4, 5, 2, 6]
        self.assertEqual(
            longest_unique_bruteforce(sample),
            longest_unique_sliding_window(sample),
        )
        self.assertEqual(
            window_max_naive(sample, 3),
            window_max_monotonic_deque(sample, 3),
        )
        res = benchmark_all()
        self.assertGreater(res["speedup1"], 2.0)
        self.assertGreater(res["speedup2"], 2.0)

    def test_claude_tool_schema_and_prompt_cache(self) -> None:
        ok = validate_tool_call({"order_id": "ORD-8821", "refund_usd": 45, "reason": "damaged"})
        bad = validate_tool_call({"order_id": "X1", "refund_usd": "45", "reason": "unknown"})
        self.assertFalse(ok["is_error"])
        self.assertTrue(bad["is_error"])
        self.assertGreaterEqual(len(bad["errors"]), 3)

        good = simulate_prompt_cache(static_first=True)
        broken = simulate_prompt_cache(static_first=False)
        self.assertEqual(good.cache_hit_rate, 100.0)
        self.assertLess(good.total_input_units, broken.total_input_units * 0.4)


if __name__ == "__main__":
    unittest.main()
