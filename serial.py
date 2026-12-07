"""Serial version (one thread, one process) - the reference.
Usage: python3 serial.py input.csv outdir [--no-write]"""
import argparse
import time

import common as c

ap = argparse.ArgumentParser()
ap.add_argument("input")
ap.add_argument("outdir")
ap.add_argument("--no-write", action="store_true")
a = ap.parse_args()

mem = c.MemorySampler()
mem.start()
data = c.load_input(a.input)                      # NOT timed: input fully in memory first
n_rec = len(data[0])
n_students = n_rec // 5

t0 = time.perf_counter()                          # ---- timed processing phase starts
num, den, cl, dist = c.process_chunk(data, 0, n_rec, n_students)
gpas = c.make_gpas(num, den, n_students)
groups = c.group_by_class(gpas, cl, n_students)
ranked = {cid: c.rank_class(lst) for cid, lst in groups.items()}
t1 = time.perf_counter()                          # ---- timed processing phase ends

if not a.no_write:
    c.write_outputs(a.outdir, gpas, ranked, dist, n_students)
peak = mem.stop()
print(f"PROCESSING_TIME={t1 - t0:.4f}")
print(f"PEAK_MB={peak:.1f}")
