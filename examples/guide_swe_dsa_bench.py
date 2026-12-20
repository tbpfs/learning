"""Live DSA complexity benchmarks for Big-Tech SWE Interview Roadmap Guide.

1) Longest unique subarray: O(n^2) brute force vs O(n) sliding window.
2) Sliding window maximum: O(n*k) naive slice max vs O(n) monotonic deque.
"""
from __future__ import annotations

import random
import time
from collections import deque


def longest_unique_bruteforce(nums: list[int]) -> int:
    best = 0
    n = len(nums)
    for i in range(n):
        seen: set[int] = set()
        for j in range(i, n):
            if nums[j] in seen:
                break
            seen.add(nums[j])
            if j - i + 1 > best:
                best = j - i + 1
    return best


def longest_unique_sliding_window(nums: list[int]) -> int:
    last_pos: dict[int, int] = {}
    left = 0
    best = 0
    for right, val in enumerate(nums):
        if val in last_pos and last_pos[val] >= left:
            left = last_pos[val] + 1
        last_pos[val] = right
        if right - left + 1 > best:
            best = right - left + 1
    return best


def window_max_naive(nums: list[int], k: int) -> list[int]:
    return [max(nums[i : i + k]) for i in range(len(nums) - k + 1)]


def window_max_monotonic_deque(nums: list[int], k: int) -> list[int]:
    dq: deque[int] = deque()
    out: list[int] = []
    for i, val in enumerate(nums):
        while dq and dq[0] <= i - k:
            dq.popleft()
        while dq and nums[dq[-1]] <= val:
            dq.pop()
        dq.append(i)
        if i >= k - 1:
            out.append(nums[dq[0]])
    return out


def benchmark_all() -> dict[str, object]:
    rng = random.Random(42)
    arr1 = [rng.randint(0, 600) for _ in range(4000)]

    t0 = time.perf_counter()
    b_ans = longest_unique_bruteforce(arr1)
    t_bf = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    s_ans = longest_unique_sliding_window(arr1)
    t_sw = (time.perf_counter() - t1) * 1000.0
    assert b_ans == s_ans

    arr2 = [rng.randint(0, 100000) for _ in range(25000)]
    k = 400
    t2 = time.perf_counter()
    n_out = window_max_naive(arr2, k)
    t_naive = (time.perf_counter() - t2) * 1000.0

    t3 = time.perf_counter()
    d_out = window_max_monotonic_deque(arr2, k)
    t_dq = (time.perf_counter() - t3) * 1000.0
    assert n_out == d_out

    return {
        "n1": len(arr1),
        "ans1": s_ans,
        "bf_ms": round(t_bf, 2),
        "sw_ms": round(t_sw, 2),
        "speedup1": round(t_bf / max(t_sw, 1e-6), 1),
        "n2": len(arr2),
        "k2": k,
        "naive_ms": round(t_naive, 2),
        "dq_ms": round(t_dq, 2),
        "speedup2": round(t_naive / max(t_dq, 1e-6), 1),
        "out_len": len(d_out),
    }


def main() -> None:
    r = benchmark_all()
    print(
        f"[SLIDING-WINDOW] n={r['n1']} ans={r['ans1']} "
        f"O(n^2)={r['bf_ms']}ms vs O(n)={r['sw_ms']}ms ({r['speedup1']}x faster)"
    )
    print(
        f"[MONOTONIC-DEQUE] n={r['n2']} k={r['k2']} windows={r['out_len']} "
        f"O(nk)={r['naive_ms']}ms vs O(n)={r['dq_ms']}ms ({r['speedup2']}x faster)"
    )


if __name__ == "__main__":
    main()
