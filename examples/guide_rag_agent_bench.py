"""Live benchmark for LLM/RAG/Agent System Design Interview Guide.

1) Pre-Filtering ACL vs Post-Filtering ACL in Hybrid BM25+Dense RRF Retrieval.
2) Deterministic Agent FSM with Idempotency Key & Step/Budget Circuit Breaker.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Doc:
    doc_id: str
    tenant: str
    acl_roles: frozenset[str]
    bm25: float
    dense: float


def rrf_fuse(
    docs: list[Doc], top_k: int = 3, k: int = 60
) -> list[tuple[str, float]]:
    bm25_rank = {
        d.doc_id: idx
        for idx, d in enumerate(sorted(docs, key=lambda x: -x.bm25), start=1)
    }
    dense_rank = {
        d.doc_id: idx
        for idx, d in enumerate(sorted(docs, key=lambda x: -x.dense), start=1)
    }
    scored = [
        (d.doc_id, 1.0 / (k + bm25_rank[d.doc_id]) + 1.0 / (k + dense_rank[d.doc_id]))
        for d in docs
    ]
    scored.sort(key=lambda x: -x[1])
    return scored[:top_k]


def benchmark_acl_rag(n_docs: int = 2000, top_k: int = 3) -> dict[str, float | int]:
    rng = random.Random(42)
    docs: list[Doc] = []
    # Top-scoring docs belong to tenant_admin; target user only has tenant_eng access
    for i in range(n_docs):
        if i < 40:
            docs.append(Doc(f"adm-{i:04d}", "acme", frozenset({"admin"}), 18.0 - i * 0.1, 0.96 - i * 0.002))
        else:
            tenant = "acme" if i % 2 == 0 else "other"
            role = "eng" if i % 5 == 0 else "finance"
            docs.append(Doc(f"doc-{i:04d}", tenant, frozenset({role}), rng.uniform(1.0, 12.0), rng.uniform(0.2, 0.88)))

    t0 = time.perf_counter()
    post_candidates = rrf_fuse(docs, top_k=top_k)
    by_id = {d.doc_id: d for d in docs}
    post_allowed = [
        did for did, _ in post_candidates
        if by_id[did].tenant == "acme" and "eng" in by_id[did].acl_roles
    ]
    post_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    allowed_pool = [d for d in docs if d.tenant == "acme" and "eng" in d.acl_roles]
    pre_allowed = [did for did, _ in rrf_fuse(allowed_pool, top_k=top_k)]
    pre_ms = (time.perf_counter() - t1) * 1000.0

    return {
        "corpus": n_docs,
        "allowed_pool": len(allowed_pool),
        "post_hits": len(post_allowed),
        "pre_hits": len(pre_allowed),
        "post_ms": round(post_ms, 3),
        "pre_ms": round(pre_ms, 3),
        "top_pre": pre_allowed[0] if pre_allowed else "",
    }


class DeterministicAgentRunner:
    """Enforces idempotent tool execution and strict max_steps / token budget breaker."""

    def __init__(self, max_steps: int = 4, max_tokens: int = 3000) -> None:
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.idempotency_cache: dict[str, dict[str, object]] = {}
        self.side_effect_count = 0

    def execute_tool(self, idempotency_key: str, amount_usd: int) -> dict[str, object]:
        if idempotency_key in self.idempotency_cache:
            return {"cached": True, **self.idempotency_cache[idempotency_key]}
        self.side_effect_count += 1
        result = {"charge_id": f"chg_{self.side_effect_count}", "amount_usd": amount_usd}
        self.idempotency_cache[idempotency_key] = result
        return {"cached": False, **result}

    def run_plan(self, actions: list[tuple[str, int, int]]) -> dict[str, object]:
        tokens_used = 0
        steps_done = 0
        stop_reason = "COMPLETED"
        cached_replays = 0
        for key, amount, step_tokens in actions:
            if steps_done >= self.max_steps:
                stop_reason = "MAX_STEPS_CIRCUIT_OPEN"
                break
            if tokens_used + step_tokens > self.max_tokens:
                stop_reason = "TOKEN_BUDGET_CIRCUIT_OPEN"
                break
            out = self.execute_tool(key, amount)
            if out["cached"]:
                cached_replays += 1
            tokens_used += step_tokens
            steps_done += 1
        return {
            "steps_done": steps_done,
            "side_effects": self.side_effect_count,
            "cached_replays": cached_replays,
            "tokens_used": tokens_used,
            "stop_reason": stop_reason,
        }


def main() -> None:
    rag = benchmark_acl_rag()
    print(
        f"[ACL-RAG] corpus={rag['corpus']} allowed_pool={rag['allowed_pool']} "
        f"post_filter_hits={rag['post_hits']}/3 ({rag['post_ms']}ms) "
        f"pre_filter_hits={rag['pre_hits']}/3 ({rag['pre_ms']}ms) top={rag['top_pre']}"
    )
    runner = DeterministicAgentRunner(max_steps=4, max_tokens=3000)
    # 3 retries with identical idempotency_key + 2 extra steps to trigger max_steps breaker
    plan = [
        ("ord-901-pay", 49, 600),
        ("ord-901-pay", 49, 550),
        ("ord-901-pay", 49, 550),
        ("ord-902-pay", 99, 600),
        ("ord-903-pay", 29, 600),
    ]
    res = runner.run_plan(plan)
    print(
        f"[AGENT-FSM] steps={res['steps_done']} actual_charges={res['side_effects']} "
        f"cached_replays={res['cached_replays']} tokens={res['tokens_used']} "
        f"stop_reason={res['stop_reason']}"
    )


if __name__ == "__main__":
    main()
