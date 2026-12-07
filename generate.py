"""Step 1: data generator.  Usage: python3 generate.py --reg 235205 [--n 1200000] [--out input.csv]
d = last digit of Reg#.  N starts at (d+1)*200000 (must be a multiple of 5).
Students S = N/5, each has ONE random class (1..20) and 5 DIFFERENT random courses (C01..C40)."""
import argparse
import random

ap = argparse.ArgumentParser()
ap.add_argument("--reg", required=True, help="your full Reg# (used as the random seed)")
ap.add_argument("--n", type=int, default=None, help="number of records N (default (d+1)*200000)")
ap.add_argument("--out", default="input.csv")
a = ap.parse_args()

d = int(a.reg[-1])
N = a.n if a.n else (d + 1) * 200_000
assert N % 5 == 0, "N must be a multiple of 5"
S = N // 5
rnd = random.Random(int(a.reg))              # same Reg# -> same data (repeatable)

rows = []
for sid in range(1, S + 1):
    cls = rnd.randint(1, 20)
    for k in rnd.sample(range(1, 41), 5):
        rows.append(f"{sid},{cls},C{k:02d},{(k % 4) + 1},{rnd.randint(0, 100)}\n")
rnd.shuffle(rows)                              # records of a student are now scattered
with open(a.out, "w", newline="") as f:
    f.write("student_id,class_id,course_code,credit_hours,marks\n")
    f.writelines(rows)
print(f"d={d}  N={N}  students={S}  written to {a.out}")
