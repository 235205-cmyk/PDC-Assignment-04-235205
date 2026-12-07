# PDC Assignment 04 - Parallel Result Processing (Python, multiprocessing)
Needs: Ubuntu, Python 3.10+, at least 4 cores.  `pip install psutil matplotlib python-docx`

```
python3 find_size.py --reg 235205                        # size rule: N=(d+1)*200000, +1,000,000 until serial >= 2 s; writes input.csv
python3 serial.py input.csv out_serial                  # serial reference, prints PROCESSING_TIME and PEAK_MB
python3 parallel.py input.csv out_parallel --workers 4  # parallel version
diff -r out_serial out_parallel                         # no output = identical
python3 benchmark.py input.csv                          # 5 runs x (serial, 1, 2, 4, 8 workers), memory, charts -> results.json
python3 fill_report.py --github https://github.com/YOU/pdc-a4   # fills A4_235205_template.docx -> A4_235205.docx
```
Close other heavy programs before `benchmark.py`. Do not upload input.csv to GitHub.
