"""Runs all measurements for the report and makes the charts.
Usage: python3 benchmark.py input.csv [--runs 5]
 - serial + parallel with 1, 2, 4, 8 workers, each run in a FRESH process, 5 times -> MEDIAN
 - peak memory (sum of all processes), diff of the three output files, speedup, efficiency
 - Amdahl serial fraction from S(p):  f = (1/S - 1/p) / (1 - 1/p)
 - writes results.json, results.csv, speedup.png, efficiency.png
Close other heavy programs first!"""
import argparse
import json
import statistics
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("input")
ap.add_argument("--runs", type=int, default=5)
a = ap.parse_args()


def run(cmd):
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    kv = dict(l.split("=") for l in out.split() if "=" in l)
    return float(kv["PROCESSING_TIME"]), float(kv["PEAK_MB"])


def many(cmd):
    r = [run(cmd) for _ in range(a.runs)]
    return [x[0] for x in r], [x[1] for x in r]


res = {"runs": a.runs, "serial": {}, "parallel": {}}
t, m = many([sys.executable, "serial.py", a.input, "out_serial", "--no-write"])
res["serial"] = {"times": t, "median": statistics.median(t), "peak_mb": max(m)}
print("serial", res["serial"])
ts = res["serial"]["median"]
for p in (1, 2, 4, 8):
    cmd = [sys.executable, "parallel.py", a.input, "out_parallel", "--workers", str(p), "--no-write"]
    t, m = many(cmd)
    med = statistics.median(t)
    s = ts / med
    f = None if p == 1 else (1 / s - 1 / p) / (1 - 1 / p)
    res["parallel"][p] = {"times": t, "median": med, "speedup": s, "efficiency": s / p,
                          "peak_mb": max(m), "serial_fraction": f}
    print(p, res["parallel"][p])

# design experiment: ranking inside the workers (parallel) instead of in the parent, p = 4
t, m = many([sys.executable, "parallel.py", a.input, "out_parallel", "--workers", "4", "--no-write", "--parallel-ranking"])
res["parallel_ranking_p4"] = {"times": t, "median": statistics.median(t)}
print("p=4 with parallel ranking", res["parallel_ranking_p4"])

# conflict 5 experiment: lock vs per-worker counters (p = 4), median of `runs`
lk, pw = [], []
for _ in range(a.runs):
    o = subprocess.run([sys.executable, "lock_experiment.py", a.input, "4"], capture_output=True, text=True, check=True).stdout
    kv = dict(l.split("=") for l in o.split() if "=" in l)
    lk.append(float(kv["LOCK_TIME"])); pw.append(float(kv["PER_WORKER_MERGE_TIME"]))
res["lock_experiment"] = {"lock_median": statistics.median(lk), "per_worker_median": statistics.median(pw)}
print("lock experiment", res["lock_experiment"])

# profile of the SERIAL processing phase (cProfile) - top lines
prof = subprocess.run([sys.executable, "profile_serial.py", a.input], capture_output=True, text=True, check=True).stdout.splitlines()
start = next(i for i, l in enumerate(prof) if "ncalls" in l)
res["profile"] = [l[:110] for l in prof[start:start + 8]]

# machine information (lscpu)
try:
    lscpu = subprocess.run(["lscpu"], capture_output=True, text=True).stdout
    info = dict(l.split(":", 1) for l in lscpu.splitlines() if ":" in l)
    res["cpu_model"] = info.get("Model name", "?").strip()
    res["cores"] = info.get("CPU(s)", "?").strip()
except Exception:
    res["cpu_model"], res["cores"] = "?", "?"
import platform
res["python"] = platform.python_version()
res["input_records"] = int(subprocess.run(["wc", "-l", a.input], capture_output=True, text=True).stdout.split()[0]) - 1

# correctness: write the real outputs once and compare with diff
subprocess.run([sys.executable, "serial.py", a.input, "out_serial"], check=True, capture_output=True)
pc = [sys.executable, "parallel.py", a.input, "out_parallel", "--workers", "4"]
subprocess.run(pc, check=True, capture_output=True)
d = subprocess.run(["diff", "-r", "out_serial", "out_parallel"], capture_output=True, text=True)
res["diff_identical"] = d.returncode == 0
print("diff identical:", res["diff_identical"])

json.dump(res, open("results.json", "w"), indent=2)
with open("results.csv", "w") as f:
    f.write("version,workers,median_s,speedup,efficiency,peak_mb\n")
    f.write(f"serial,1,{ts:.4f},1.000,1.000,{res['serial']['peak_mb']:.1f}\n")
    for p, r in res["parallel"].items():
        f.write(f"parallel,{p},{r['median']:.4f},{r['speedup']:.3f},{r['efficiency']:.3f},{r['peak_mb']:.1f}\n")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ps = list(res["parallel"])
sp = [res["parallel"][p]["speedup"] for p in ps]
ef = [res["parallel"][p]["efficiency"] for p in ps]
plt.figure(figsize=(5.5, 3.6))
plt.plot(ps, sp, "o-", label="measured S(p)")
plt.plot(ps, ps, "--", label="ideal S(p) = p")
plt.axhline(2.0, color="gray", lw=0.8, ls=":", label="target S(4) = 2.0")
plt.xlabel("workers p"); plt.ylabel("speedup"); plt.xticks(ps); plt.grid(alpha=.3); plt.legend()
plt.title("Speedup"); plt.tight_layout(); plt.savefig("speedup.png", dpi=200); plt.close()
plt.figure(figsize=(5.5, 3.6))
plt.plot(ps, ef, "o-", color="tab:green")
plt.axhline(1.0, color="gray", lw=0.8, ls="--")
plt.xlabel("workers p"); plt.ylabel("efficiency E(p) = S(p)/p"); plt.xticks(ps); plt.ylim(0, 1.1); plt.grid(alpha=.3)
plt.title("Efficiency"); plt.tight_layout(); plt.savefig("efficiency.png", dpi=200); plt.close()
print("saved results.json, results.csv, speedup.png, efficiency.png")
