"""Size rule of the assignment: start with N = (d+1)*200000; if the SERIAL processing time is
less than 2 seconds, increase N by 1,000,000 and try again, until it takes at least 2 seconds.
Usage: python3 find_size.py --reg 235205      (writes input.csv with the final N, prints it)
Take a screenshot of the last output for the checkpoint."""
import argparse, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument("--reg", required=True)
ap.add_argument("--out", default="input.csv")
a = ap.parse_args()
n = (int(a.reg[-1]) + 1) * 200_000
while True:
    subprocess.run([sys.executable, "generate.py", "--reg", a.reg, "--n", str(n), "--out", a.out], check=True)
    o = subprocess.run([sys.executable, "serial.py", a.out, "out_serial", "--no-write"],
                       capture_output=True, text=True, check=True).stdout
    t = float(dict(l.split("=") for l in o.split())["PROCESSING_TIME"])
    print(f"N={n:,}  serial processing time = {t:.3f} s")
    if t >= 2.0:
        print(f"FINAL N = {n:,}  (serial {t:.3f} s >= 2 s)")
        break
    n += 1_000_000
