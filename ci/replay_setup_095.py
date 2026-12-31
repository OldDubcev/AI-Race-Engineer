"""Developer-only read-only playback audit of an explicitly supplied local archive.

No user or telemetry identifiers in output. Not a replacement for production's
profile/recording authorization; never invoked by the application.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import monotonic
from statistics import median

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from data_core_replay import MAX_BATCH
from replay_flashback_090 import build_clean_index_090
from replay_stream_090 import ReplayPacketCursor090, ReplayTimelineError090
from setup_run_evidence import read_run_evidence
from setup_corner_phases import classify_lap_phases
from setup_diagnostics import observe_lap, diagnose_recording


def audit(path, *, progress=None):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Select a local original SQLite archive, not a symlink")
    path=path.resolve(strict=True)
    signature=lambda: (path.stat().st_size,path.stat().st_mtime_ns)
    initial=signature()
    def authorized(profile,p):
        return profile=="local-audit" and p==path and signature()==initial

    start=monotonic()
    index=build_clean_index_090(path,profile_id="local-audit",authorize=authorized)
    if index.unresolved_flashback or index.unresolved_restart or not len(index.references):
        raise ReplayTimelineError090("Unresolved or empty replay chronology")
    indexed=monotonic()
    if progress:
        progress("index",len(index.references))
    with ReplayPacketCursor090(path,profile_id="local-audit",authorize=authorized) as cursor:
        first=cursor.read_sequences([index.references[0].sequence])[0].packet
        uid,player=first[7:15].hex(),first[27]
        def report(start,end):
            if progress and start%(MAX_BATCH*400)==0:
                progress("read",end)
        laps=read_run_evidence(cursor,index,recording_id="local-recording",
                session_uid=uid,player_index=player,progress=report)
    phases=[classify_lap_phases(lap) for lap in laps]
    if not authorized("local-audit",path):
        raise ReplayTimelineError090("Source changed during audit")
    windows=[w for p in phases for w in p.windows]
    observations=[s for lap in laps for s in observe_lap(lap)]
    reports=diagnose_recording(laps)
    result={
        "retained_packets":len(index.references),
        "flashbacks":index.flashback_count,
        "discarded_packets":index.discarded_references,
        "discarded_previous_epoch":index.discarded_previous_epoch,
        "untimed_events":index.untimed_events,
        "completed_observations":len(laps),
        "prefilter_pass":sum(l.eligible for l in laps),
        "ab_metadata_laps":sum(l.eligible and l.conditions is not None for l in laps),
        "distance_bins":sum(len(l.samples) for l in laps),
        "measured_phase_bins":sum(p.measured_bins for p in phases),
        "phase_windows":len(windows),
        "classified_bins":sum(len(w.points) for w in windows),
        "diagnostic_observations":dict(Counter(s.code for s in observations)),
        "diagnosis_status":dict(Counter(r.status for r in reports)) or {"insufficient_comparable_laps":1},
        "setup_hypotheses":sum(len(r.diagnoses) for r in reports),
        "phase_counts":dict(Counter(p.phase for w in windows for p in w.points)),
        "exclusions":dict(Counter(r for l in laps for r in l.exclusions)),
        "median_coverage":round(median(l.coverage for l in laps),3) if laps else None,
        "index_seconds":round(indexed-start,2),
        "analysis_seconds":round(monotonic()-indexed,2),
        "source_stat_unchanged":True,
    }
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    args=parser.parse_args()
    def progress(stage,n):
        print(f"{stage}: {n:,} references",file=sys.stderr,flush=True)
    print(json.dumps(audit(args.archive,progress=progress),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
