"""Parallel version (Python: PROCESSES, because of the GIL).
Usage: python3 parallel.py input.csv outdir --workers 4 [--parallel-ranking] [--no-write]

Plan (see the dependency diagram in the report):
  Stage 1  PARALLEL  : split the records into `workers` equal chunks; each process makes its own
                       partial integer sums (no locks, no shared variables).
  Stage 2  SERIAL    : parent adds the partial sums (merge) and computes the GPAs.
  Stage 3  SERIAL    : ranking of the 20 classes in the parent. The classes are independent, so it COULD be
                       parallel (--parallel-ranking), but my measurements showed that sending the class lists
                       to the workers costs more than it saves, so the default is serial.
Processes are created with fork, so the big input arrays are inherited, not copied/pickled
(array('i') is ONE object, so copy-on-write does not duplicate it).
Process creation and data transfer are INSIDE the timed phase."""
import argparse
import multiprocessing as mp
import time

import common as c

DATA = None          # set before the pool is created; children inherit it (fork)
N_STUDENTS = 0


def stage1(bounds):
    return c.process_chunk(DATA, bounds[0], bounds[1], N_STUDENTS)


def stage3(item):
    cid, lst = item
    return cid, c.rank_class(lst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("outdir")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--parallel-ranking", action="store_true", help="rank the classes in the workers (experiment)")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()

    mem = c.MemorySampler()
    mem.start()
    DATA = c.load_input(a.input)                  # NOT timed
    n_rec = len(DATA[0])
    N_STUDENTS = n_rec // 5
    p = a.workers

    t0 = time.perf_counter()                      # ---- timed phase starts (includes pool start-up)
    ctx = mp.get_context("fork")
    # one chunk per worker: every extra chunk adds one more partial result to merge
    n_chunks = p
    step = -(-n_rec // n_chunks)
    chunks = [(i, min(i + step, n_rec)) for i in range(0, n_rec, step)]
    with ctx.Pool(p) as pool:
        parts = pool.map(stage1, chunks, chunksize=1)          # stage 1 (parallel)
        num, den, cl, dist = c.merge(parts, N_STUDENTS)        # stage 2 (serial)
        gpas = c.make_gpas(num, den, N_STUDENTS)
        groups = c.group_by_class(gpas, cl, N_STUDENTS)
        if a.parallel_ranking:                                 # stage 3 as an experiment (parallel, by class)
            ranked = dict(pool.map(stage3, list(groups.items()), chunksize=1))
        else:                                                  # stage 3 final design (serial)
            ranked = {cid: c.rank_class(lst) for cid, lst in groups.items()}
    t1 = time.perf_counter()                      # ---- timed phase ends

    if not a.no_write:
        c.write_outputs(a.outdir, gpas, ranked, dist, N_STUDENTS)
    peak = mem.stop()
    print(f"PROCESSING_TIME={t1 - t0:.4f}")
    print(f"PEAK_MB={peak:.1f}")
