"""Live reproduction & fix drills for Code Review & AI Debugging Interview Guide.

1) Tenant-aware caching fix for N+1 lookups & cross-tenant cache key leakage.
2) Thread-safe inventory reservation fixing AI-generated TOCTOU overselling race.
"""
from __future__ import annotations

import threading
import time


def benchmark_tenant_cache(n_orders: int = 2000) -> dict[str, object]:
    db_prices = {
        (f"t{t}", f"sku-{s}"): 100 + t * 50 + s
        for t in range(2)
        for s in range(25)
    }
    orders = [(f"t{i % 2}", f"sku-{i % 25}") for i in range(n_orders)]

    # Buggy AI version: caches only by sku -> cross-tenant price leak!
    leaky_cache: dict[str, int] = {}
    wrong_prices = 0
    for tenant, sku in orders:
        if sku not in leaky_cache:
            leaky_cache[sku] = db_prices[(tenant, sku)]
        if leaky_cache[sku] != db_prices[(tenant, sku)]:
            wrong_prices += 1

    # Fixed version: composite key (tenant, sku) eliminates both N+1 and leakage
    safe_cache: dict[tuple[str, str], int] = {}
    db_calls = 0
    safe_mismatches = 0
    t0 = time.perf_counter()
    for tenant, sku in orders:
        key = (tenant, sku)
        if key not in safe_cache:
            db_calls += 1
            safe_cache[key] = db_prices[key]
        if safe_cache[key] != db_prices[key]:
            safe_mismatches += 1
    safe_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "orders": n_orders,
        "leaky_wrong_prices": wrong_prices,
        "safe_db_calls": db_calls,
        "safe_mismatches": safe_mismatches,
        "safe_ms": round(safe_ms, 3),
    }


def run_toctou_race(use_lock: bool, initial_stock: int = 10, n_threads: int = 20) -> dict[str, int]:
    stock = initial_stock
    approved = 0
    lock = threading.Lock()
    barrier = threading.Barrier(n_threads)

    def worker() -> None:
        nonlocal stock, approved
        barrier.wait()
        if use_lock:
            with lock:
                if stock > 0:
                    time.sleep(0.001)
                    stock -= 1
                    approved += 1
        else:
            if stock > 0:
                time.sleep(0.001)
                stock -= 1
                approved += 1

    threads = [threading.Thread(target=worker) for _ in range(n_threads)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()

    return {
        "initial": initial_stock,
        "approved": approved,
        "final_stock": stock,
        "oversold": max(0, approved - initial_stock),
    }


def main() -> None:
    c = benchmark_tenant_cache()
    print(
        f"[CACHE-KEY] orders={c['orders']} leaky_wrong_prices={c['leaky_wrong_prices']} "
        f"fixed_db_calls={c['safe_db_calls']} fixed_mismatches={c['safe_mismatches']} "
        f"elapsed={c['safe_ms']}ms"
    )
    unsafe = run_toctou_race(use_lock=False)
    safe = run_toctou_race(use_lock=True)
    print(
        f"[TOCTOU-UNSAFE] approved={unsafe['approved']}/{unsafe['initial']} "
        f"final_stock={unsafe['final_stock']} oversold={unsafe['oversold']}"
    )
    print(
        f"[TOCTOU-LOCKED] approved={safe['approved']}/{safe['initial']} "
        f"final_stock={safe['final_stock']} oversold={safe['oversold']}"
    )


if __name__ == "__main__":
    main()
