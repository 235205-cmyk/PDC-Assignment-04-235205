"""Conflict 5 experiment: shared counters + lock  vs  per-worker counters merged at the end.
Only the grade-distribution counting is tested. Usage: python3 lock_experiment.py input.csv [workers]"""
import multiprocessing as mp
import sys
import time

import common as c

DATA = None
SHARED = None
LOCK = None


def with_lock(b):
    sid, cls, crs, mk = DATA
    for k, m in zip(crs[b[0]:b[1]], mk[b[0]:b[1]]):
        i = k * c.N_GRADES + c.GRADE_OF[m]
        with LOCK:                       # every record waits for the lock
            SHARED[i] += 1


def per_worker(b):
    return c.process_chunk(DATA, b[0], b[1], len(DATA[0]) // 5)[3]


if __name__ == "__main__":
    DATA = c.load_input(sys.argv[1])
    p = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    n = len(DATA[0])
    step = -(-n // p)
    chunks = [(i, min(i + step, n)) for i in range(0, n, step)]
    ctx = mp.get_context("fork")
    SHARED = ctx.Array("i", (c.S_COURSES + 1) * c.N_GRADES, lock=False)
    LOCK = ctx.Lock()

    t = time.perf_counter()
    with ctx.Pool(p) as pool:
        pool.map(with_lock, chunks)
    t_lock = time.perf_counter() - t

    t = time.perf_counter()
    with ctx.Pool(p) as pool:
        parts = pool.map(per_worker, chunks)
    total = [sum(x) for x in zip(*parts)]
    t_merge = time.perf_counter() - t

    print(f"LOCK_TIME={t_lock:.3f}")
    print(f"PER_WORKER_MERGE_TIME={t_merge:.3f}")
    print(f"SAME_RESULT={list(SHARED) == total}")
