"""cProfile of ONLY the processing phase of the serial version (to find the slowest steps).
Usage: python3 profile_serial.py input.csv"""
import cProfile
import io
import pstats
import sys

import common as c

data = c.load_input(sys.argv[1])
n = len(data[0])
S = n // 5


def processing():
    num, den, cl, dist = c.process_chunk(data, 0, n, S)
    gpas = c.make_gpas(num, den, S)
    groups = c.group_by_class(gpas, cl, S)
    return {cid: c.rank_class(l) for cid, l in groups.items()}


pr = cProfile.Profile()
pr.runcall(processing)
s = io.StringIO()
pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(8)
print(s.getvalue())
