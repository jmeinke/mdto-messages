"""Measure traced peak allocations separately from timed runs."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter
import tracemalloc

from markdown_it import MarkdownIt
from mdto_messages import convert

for workload in json.loads(Path(__file__).with_name("workloads.json").read_text(encoding="utf-8")):
    source=workload["block"]*workload["repeat"]
    start=perf_counter()
    for engine,render in [("library",lambda s:convert(s,"email").html),("markdown-it-html",MarkdownIt().enable(["table","strikethrough"]).render)]:
        times=[]
        for _ in range(6):
            start=perf_counter()
            result=render(source)
            times.append((perf_counter()-start)*1000)
        tracemalloc.start()
        render(source)
        _,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(json.dumps(dict(name=workload["name"],engine=engine,inputBytes=len(source.encode()),
            outputBytes=len(result.encode()),medianMs=round(median(times[1:]),3),peakBytes=peak)))
