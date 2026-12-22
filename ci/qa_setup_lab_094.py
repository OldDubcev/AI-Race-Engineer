"""Bounded synthetic workload, not target-PC measurement."""
import json
from pathlib import Path
import sys
from time import perf_counter
import tracemalloc

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"app"),str(ROOT/"tests")]
from live_protocol_090 import LiveAccumulator090
from setup_lab_model import SetupLabModel
from test_weekend_engineering import session,team,setup
from test_data_core_replay import motion


def main():
    acc=LiveAccumulator090()
    model=SetupLabModel()
    source=object()
    packets=(session(),team(),setup(1,60),motion(1,.25))
    tracemalloc.start()
    start=perf_counter()
    count=12000
    for i in range(count):
        tick=i/240
        if not acc.ingest(packets[i%4],tick):
            raise RuntimeError("Synthetic UDP decode failed")
        if i%120==119:
            model.update(acc.snapshot(tick),profile_id="qa",source=source,now=tick,simulation=True)
    elapsed=perf_counter()-start
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    if model.counter!=1 or len(model.versions)!=1 or len(acc.data)>150:
        raise RuntimeError("Unbounded state or duplicate setup")
    if elapsed>30 or peak>16*1024**2:
        raise RuntimeError("Synthetic Data Core budget exceeded")
    out=ROOT/"out/setup-lab-094-qa.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"source":"synthetic in-memory, tracemalloc enabled",
        "packets":count,"elapsed_s":elapsed,"packets_per_second":count/elapsed,
        "peak_traced_bytes":peak,"versions":len(model.versions)},indent=2))
    print(out.read_text())


if __name__=="__main__":
    main()
