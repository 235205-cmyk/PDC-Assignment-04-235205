"""Shared code for the serial and parallel versions (Assignment 4, CS-426).

All money-like maths is done with WHOLE NUMBERS so serial and parallel give
exactly the same answer:
  grade points are stored x100 (A- = 367), GPA is rounded with integer maths.
"""
import csv
import os
import threading
import time
from array import array

S_COURSES = 40
N_GRADES = 9
GRADES = ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "F"]
POINTS100 = [400, 367, 333, 300, 267, 233, 200, 167, 0]     # grade points x 100
LOWER = [85, 80, 75, 70, 65, 60, 55, 50, 0]                  # lowest mark of each grade

# marks 0..100 -> grade index (look-up table, much faster than if/else)
GRADE_OF = [0] * 101
for _m in range(101):
    for _g, _low in enumerate(LOWER):
        if _m >= _low:
            GRADE_OF[_m] = _g
            break

# credit hours of course Ck = (k mod 4) + 1 ; index 0 is unused
CREDIT = [0] + [(k % 4) + 1 for k in range(1, S_COURSES + 1)]


def load_input(path):
    """Read input.csv into compact typed arrays (low memory: 4 bytes per value)."""
    sid, cls, crs, mk = array("i"), array("i"), array("b"), array("b")
    with open(path, newline="") as f:
        rd = csv.reader(f)
        next(rd)                                    # header
        for r in rd:
            sid.append(int(r[0]))
            cls.append(int(r[1]))
            crs.append(int(r[2][1:]))               # "C07" -> 7
            mk.append(int(r[4]))                    # r[3] (credit hours) is derived from course
    return sid, cls, crs, mk


def process_chunk(data, start, end, n_students):
    """STAGE 1 - the work that can run in parallel.
    Goes over records start..end-1 and returns PARTIAL results:
      num[s] = sum(grade_points100 * credit)   den[s] = sum(credit)
      cl[s]  = class of student s              dist[k*9+g] = grade counts
    Only integers are added, so adding the partial results in any order is exact.
    """
    sid, cls, crs, mk = data
    num = [0] * (n_students + 1)
    den = [0] * (n_students + 1)
    cl = [0] * (n_students + 1)
    dist = [0] * ((S_COURSES + 1) * N_GRADES)
    for s, c, k, m in zip(sid[start:end], cls[start:end], crs[start:end], mk[start:end]):
        g = GRADE_OF[m]
        cr = CREDIT[k]
        num[s] += POINTS100[g] * cr
        den[s] += cr
        cl[s] = c
        dist[k * N_GRADES + g] += 1
    return num, den, cl, dist


def merge(parts, n_students):
    """STAGE 2 - add the partial results of all workers (integer sums).
    map(add, ...) runs the loop in C, much faster than a Python for-loop."""
    from operator import add
    num = [0] * (n_students + 1)
    den = [0] * (n_students + 1)
    cl = [0] * (n_students + 1)
    dist = [0] * ((S_COURSES + 1) * N_GRADES)
    for pn, pd, pc, pdist in parts:
        num = list(map(add, num, pn))
        den = list(map(add, den, pd))
        cl = list(map(max, cl, pc))          # a student has ONE class, so max(0, class) = class
        dist = list(map(add, dist, pdist))
    return num, den, cl, dist


def gpa100(num, den):
    """GPA x 100 rounded HALF-UP using integers only: floor(num/den + 1/2)."""
    return (2 * num + den) // (2 * den)


def rank_class(students):
    """STAGE 4 - rank one class. students = list of (student_id, gpa100).
    Highest GPA = rank 1, equal GPAs share a rank, the next rank is skipped."""
    students.sort(key=lambda t: (-t[1], t[0]))
    out, prev_gpa, prev_rank = [], None, 0
    for pos, (s, g) in enumerate(students, start=1):
        rank = prev_rank if g == prev_gpa else pos
        out.append((s, g, rank))
        prev_gpa, prev_rank = g, rank
    return out


def make_gpas(num, den, n_students):
    return [0] + [gpa100(num[s], den[s]) for s in range(1, n_students + 1)]


def group_by_class(gpas, cl, n_students):
    groups = {}
    for s in range(1, n_students + 1):
        groups.setdefault(cl[s], []).append((s, gpas[s]))
    return groups


def fmt_gpa(g):
    return f"{g // 100}.{g % 100:02d}"


def write_outputs(outdir, gpas, ranked_by_class, dist, n_students):
    """Write the three output files (NOT part of the timed phase)."""
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "gpa.csv"), "w", newline="") as f:
        f.write("student_id,gpa\n")
        for s in range(1, n_students + 1):
            f.write(f"{s},{fmt_gpa(gpas[s])}\n")
    with open(os.path.join(outdir, "ranks.csv"), "w", newline="") as f:
        f.write("class_id,student_id,gpa,rank\n")
        for c in sorted(ranked_by_class):
            for s, g, r in ranked_by_class[c]:          # already sorted by rank, then id
                f.write(f"{c},{s},{fmt_gpa(g)},{r}\n")
    with open(os.path.join(outdir, "distribution.csv"), "w", newline="") as f:
        f.write("course_code,grade,count\n")
        for k in range(1, S_COURSES + 1):
            for g in range(N_GRADES):
                f.write(f"C{k:02d},{GRADES[g]},{dist[k * N_GRADES + g]}\n")


class MemorySampler(threading.Thread):
    """Samples the RAM used by this process + all its children every 5 ms and keeps the maximum (MB).
    Uses PSS (proportional set size) on Linux: pages shared between forked processes are counted
    ONCE in total (plain RSS would count the shared input arrays again in every worker).
    Falls back to RSS if PSS is not available. Needs psutil."""

    def __init__(self):
        super().__init__(daemon=True)
        import psutil
        self.p = psutil.Process()
        self.peak = 0.0
        self.running = True

    @staticmethod
    def _mem(proc):
        try:
            return proc.memory_full_info().pss
        except Exception:
            return proc.memory_info().rss

    def run(self):
        while self.running:
            try:
                total = self._mem(self.p)
                for ch in self.p.children(recursive=True):
                    try:
                        total += self._mem(ch)
                    except Exception:
                        pass
                self.peak = max(self.peak, total / 1e6)
            except Exception:
                pass
            time.sleep(0.005)

    def stop(self):
        self.running = False
        self.join()
        return self.peak
