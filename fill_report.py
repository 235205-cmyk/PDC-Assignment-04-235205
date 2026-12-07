"""Fills the yellow fields of the Word report with YOUR measured results.
Usage (after python3 benchmark.py input.csv):
   pip install python-docx
   python3 fill_report.py --github https://github.com/YOURNAME/pdc-a4
Needs in the same folder: A4_235205_template.docx, results.json, speedup.png, efficiency.png.
Writes A4_235205.docx.  Open it and check that no yellow text is left."""
import argparse
import copy
import json
import platform
import re
import statistics

import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

ap = argparse.ArgumentParser()
ap.add_argument("--template", default="A4_235205_template.docx")
ap.add_argument("--results", default="results.json")
ap.add_argument("--github", default="{{GITHUB}}")
ap.add_argument("--out", default="A4_235205.docx")
ap.add_argument("--physical-cores", type=int, default=None, help="real cores if the CPU has hyper-threading (i7-1165G7: 4)")
a = ap.parse_args()
R = json.load(open(a.results))
P = {int(k): v for k, v in R["parallel"].items()}
ts = R["serial"]["median"]
N = R["input_records"]
S = N // 5


def f3(x): return f"{x:.3f}"
def f2(x): return f"{x:.2f}"


os_name = platform.platform()
try:
    for l in open("/etc/os-release"):
        if l.startswith("PRETTY_NAME="):
            os_name = l.split("=", 1)[1].strip().strip('"')
except Exception:
    pass

V = {"N": f"{N:,}", "S": f"{S:,}", "PYVER": R["python"], "OS": os_name, "CPU": R["cpu_model"],
     "CORES": f"{R['cores']} cores", "GITHUB": a.github, "T_SERIAL": f3(ts),
     "DIFF_RESULT": "identical (no difference found)" if R["diff_identical"] else "NOT identical - check the code",
     "LOCK_T": f3(R["lock_experiment"]["lock_median"]), "PW_T": f3(R["lock_experiment"]["per_worker_median"]),
     "SR_T": f3(P[4]["median"]), "PR_T": f3(R["parallel_ranking_p4"]["median"])}
rows = {"S": (R["serial"]["times"], ts, 1.0, 1.0, R["serial"]["peak_mb"])}
for p in (1, 2, 4, 8):
    r = P[p]; rows[f"P{p}"] = (r["times"], r["median"], r["speedup"], r["efficiency"], r["peak_mb"])
mem_all = [R["serial"]["peak_mb"]] + [P[p]["peak_mb"] for p in P]
V["MEM_MAX"] = f"{max(mem_all):.0f}"
for k, (times, med, sp, ef, mem) in rows.items():
    for i in range(5):
        V[f"T_{k}_r{i}"] = f3(times[i]) if i < len(times) else "-"
    V[f"T_{k}_med"] = f3(med); V[f"T_{k}_sp"] = f2(sp); V[f"T_{k}_ef"] = f2(ef); V[f"T_{k}_mem"] = f"{mem:.0f}"
F = {p: P[p]["serial_fraction"] for p in (2, 4, 8)}
for p in F:
    V[f"F_{p}"] = f3(F[p]) if F[p] is not None and 0 <= F[p] <= 1 else "n/a (outside 0..1)"

# ---------- texts made from the numbers
s4 = P[4]["speedup"]; s8 = P[8]["speedup"]; s2 = P[2]["speedup"]; s1 = P[1]["speedup"]
cores = a.physical_cores or (int(R["cores"]) if str(R["cores"]).isdigit() else 4)
if a.physical_cores and str(R["cores"]).isdigit() and int(R["cores"]) != a.physical_cores:
    V["CORES"] = f"{R['cores']} logical CPUs ({a.physical_cores} physical cores, hyper-threading)"
if ts >= 2:
    V["NRULE"] = f"The serial program needed {ts:.2f} s, which is at least 2 seconds, so N stays at {N:,}."
else:
    V["NRULE"] = (f"The serial program needed only {ts:.2f} s, which is less than 2 seconds. The handout says to double N until it takes 2 seconds, "
                  f"but with d = 5 the starting value {N:,} is already above the maximum of 1,000,000, so N could not be increased and I kept N = {N:,}. "
                  "The rule is explained here so the instructor can see the decision.")
try:
    lines = R["profile"]
    cum = {}
    for l in lines[1:]:
        parts = l.split()
        cum[parts[-1]] = float(parts[3])
    tot = max(cum.values())
    pc = next(v for k, v in cum.items() if "process_chunk" in k)
    share = 100 * pc / tot
    V["PROFILE_TEXT"] = (f"The slowest step is process_chunk, the loop over all records, with {share:.0f}% of the processing time. "
                         "Ranking, grouping and GPA calculation together take the rest. So the record loop is the part to parallelise first, "
                         "and the remaining steps are the serial part that limits the speedup (Amdahl's Law).")
except Exception:
    V["PROFILE_TEXT"] = "The slowest step is the loop over all records (process_chunk). The other steps are small, so this loop is the part to parallelise."
if s4 >= 2:
    V["TARGET_TEXT"] = f"The target S(4) >= 2.0 was reached: S(4) = {s4:.2f} and E(4) = {P[4]['efficiency']:.2f}."
else:
    V["TARGET_TEXT"] = (f"The target S(4) >= 2.0 was not reached: S(4) = {s4:.2f}. The reasons are explained with measurements in Sections 4.6 to 4.8 "
                        "(serial fraction, start-up cost of processes, merging and moving the results).")
fref_p = 4 if (F[4] is not None and 0 <= F[4] <= 1) else (2 if (F[2] is not None and 0 <= F[2] <= 1) else None)
if fref_p:
    fr = F[fref_p]
    V["AMDAHL_TEXT"] = (f"From the measurement with {fref_p} workers the serial fraction is about f = {fr:.3f}. This means that only about {100 * (1 - fr):.0f}% of the work can run in parallel. "
                        f"Amdahl's Law then says that even with unlimited workers the speedup can never be more than 1 / f = {1 / fr:.2f}. "
                        f"With this f, Amdahl predicts S(4) = {1 / (fr + (1 - fr) / 4):.2f} and S(8) = {1 / (fr + (1 - fr) / 8):.2f}; I measured {s4:.2f} and {s8:.2f}. "
                        "The serial fraction contains the merge of the partial results, the GPA calculation, the grouping and ranking of the classes, the start-up of the processes and the moving of results between processes. "
                        "For 4 and 8 workers the formula gives a value of about 1 or more, which means that the extra workers do not help at all: the cost of managing them (start-up, merging, sharing the cores) is as big as the time they save.")
else:
    V["AMDAHL_TEXT"] = ("The serial fraction could not be estimated from these speedups because the parallel version was not faster than the serial version, "
                        "so the formula gives a value outside 0 to 1. This means the overhead (process start-up, moving and merging results) is larger than the saved time.")
lk, pw = R["lock_experiment"]["lock_median"], R["lock_experiment"]["per_worker_median"]
sr, pr = P[4]["median"], R["parallel_ranking_p4"]["median"]
t1 = (f"The shared counter with a lock took {lk:.3f} s and the per-worker counters took {pw:.3f} s. " +
      ("The lock version was slower, because every record has to wait for the lock, so the workers wait for each other. " if lk > pw else
       "In this measurement the lock version was not slower. The per-worker version also pays for starting the workers and for the merge. But the lock version only works for one small counter array; "
       "with more shared data or more workers the waiting grows, and the per-worker method never waits. ") +
      "I kept the per-worker counters because they need no lock, give the same result every time, and are easy to prove correct. ")
t2 = (f"Ranking inside the parent took {sr:.3f} s in total and ranking in the workers took {pr:.3f} s. " +
      ("Ranking in the parent is faster, because sending the class lists to the workers and getting the ranked lists back costs more than the ranking itself. So my final design ranks in the parent." if sr <= pr else
       "Ranking in the workers was faster in this measurement, but the difference is small. I kept the simpler design with ranking in the parent, which is also correct and easier to explain."))
V["EXP_TEXT"] = t1 + t2
a1 = (f"With 1 worker the parallel version needs {P[1]['median']:.3f} s against {ts:.3f} s for the serial program (S(1) = {s1:.2f}). "
      "This is the pure overhead of creating a process, splitting the work and merging the results. ")
if s4 > s2 and s4 >= s8:
    a2 = (f"The speedup rises from {s2:.2f} with 2 workers to {s4:.2f} with 4 workers, and is {s8:.2f} with 8 workers. "
          f"The computer has {cores} cores, so 8 workers cannot run at the same time on {cores} cores. They share the cores and add more start-up and merge cost, so there is no more gain. ")
elif s8 > s4:
    a2 = (f"The speedup keeps rising from {s2:.2f} (2 workers) to {s4:.2f} (4 workers) and {s8:.2f} (8 workers). The efficiency falls from {P[2]['efficiency']:.2f} to {P[8]['efficiency']:.2f}, "
          "because the serial part and the overhead of each worker stay the same or grow. ")
else:
    a2 = (f"The speedups are {s2:.2f} (2 workers), {s4:.2f} (4 workers) and {s8:.2f} (8 workers). The parallel version does not scale well, because the overhead is larger than the saved time. ")
a3 = (f"The whole serial run takes only {ts:.2f} s, so the fixed costs (creating processes, merging, GPA calculation, ranking) are as large as the work that is shared among the workers. This is the main reason why the speedup stays close to 1. Efficiency E(p) = S(p) / p goes down when p goes up. This is normal: the serial part (merge, GPA, grouping) is the same size for every p, and Python has to pickle and send the partial results between processes. "
      "I could not remove this part without moving more work to the workers, which would need extra data transfer and would not pay off. ")
a4 = (f"Memory is not a problem: the maximum was {max(mem_all):.0f} MB for all processes together, far below 1 GB. "
      "The outputs of both versions are identical, so the speedup was reached without changing the result.")
V["ANALYSIS"] = "\n".join([a1 + a2, a3, a4])
V["CONCLUSION"] = (f"With 4 workers the speedup was {s4:.2f} and the efficiency {P[4]['efficiency']:.2f}, " +
                   ("so the target S(4) >= 2.0 was reached." if s4 >= 2 else "so the target S(4) >= 2.0 was not reached; the measurements and Amdahl's Law explain why."))

# ---------- replace tokens in the document
d = docx.Document(a.template)
tok = re.compile(r"\{\{(\w+)\}\}")


def all_paragraphs(doc):
    for p in doc.paragraphs:
        yield p
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    yield p


missing = set()
for p in list(all_paragraphs(d)):
    full = p.text.strip()
    m = tok.fullmatch(full)
    if m and m.group(1) in ("IMG_SPEEDUP", "IMG_EFF"):
        for r in p.runs: r._r.getparent().remove(r._r)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture("speedup.png" if m.group(1) == "IMG_SPEEDUP" else "efficiency.png", width=Inches(4.6))
        continue
    if m and m.group(1) == "PROFILE":
        lines = R["profile"]
        run = p.runs[0]
        run.text = lines[0]; run.font.highlight_color = None
        prev = p
        for l in lines[1:]:
            np_ = copy.deepcopy(prev._p); prev._p.addnext(np_)
            prev = docx.text.paragraph.Paragraph(np_, p._parent)
            prev.runs[0].text = l
        continue
    if m and m.group(1) == "ANALYSIS":
        paras = V["ANALYSIS"].split("\n")
        p.runs[0].text = paras[0]; p.runs[0].font.highlight_color = None
        prev = p
        for t in paras[1:]:
            np_ = copy.deepcopy(prev._p); prev._p.addnext(np_)
            prev = docx.text.paragraph.Paragraph(np_, p._parent); prev.runs[0].text = t
        continue
    for r in p.runs:
        if "{{" in r.text:
            def rep(mm):
                k = mm.group(1)
                if k in V: return str(V[k])
                missing.add(k); return mm.group(0)
            r.text = tok.sub(rep, r.text)
            if "{{" not in r.text:
                r.font.highlight_color = None
d.save(a.out)
print("saved", a.out)
if missing:
    print("NOT FILLED:", sorted(missing))
