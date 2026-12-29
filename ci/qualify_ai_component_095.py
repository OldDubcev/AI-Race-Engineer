"""Qualify the actual independently downloaded AI component; no publishing."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from threading import Event

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
from ai_component import ManagedBackend, provision, MODEL_SHA, RUNTIME_SHA
from local_engineer_ai import Decision, Assessment, EngineeringAssessment, validate_engineering, permitted_checks


def main():
    # Preserve the original qualification exception on legacy Windows consoles.
    sys.stdout.reconfigure(errors="backslashreplace")
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",required=True,type=Path)
    args=parser.parse_args()
    if sys.platform!="win32":
        raise RuntimeError("Windows source qualification required")
    cache=args.cache.resolve()
    cancel=Event()
    last=None
    def notify(stage,done,total):
        nonlocal last
        current=(stage, int(done*10/total) if total else None)
        if current!=last:
            print("AI component",stage,done,total,flush=True)
            last=current
    exe,models=provision(cache,cancel,notify)
    print("Verified pinned Ollama",RUNTIME_SHA,"and Qwen3",MODEL_SHA,flush=True)
    # Scan the downloaded archive, all extracted executable/DLL files and the
    # model data before running any upstream executable. No AV exclusions.
    subprocess.run(["pwsh","-NoProfile","-File",str(ROOT/"ci/scan_defender.ps1"),
                    "-ScanPath",str(cache)],check=True)
    log=cache/"qualification-server.log"
    with log.open("wb") as output:
        def spawn(command,**kwargs):
            kwargs.update(stdout=output,stderr=subprocess.STDOUT)
            return subprocess.Popen(command,**kwargs)
        backend=ManagedBackend(cache,spawn=spawn)
        try:
            # Provision verifies the exact same sources again after antivirus.
            status=backend.model_status()
            if status!="installed":
                raise RuntimeError("Managed runtime did not recognize pinned model: "+status)
            backend.warmup()
            # Hosted CPU smoke verifies the actual new structured API;
            # smoke is not a benchmark of the provisional production budget.
            decision=Decision(("qualification",),{"stage":1,"focus":"balance","measured_laps":[
                {"lap":2,"lap_time_ms":81990,"coverage":.8,"exclusions":["traffic_near"],"fuel_used_kg":1.1},
                {"lap":3,"lap_time_ms":83000,"coverage":.9,"exclusions":[],"fuel_used_kg":1.05}]},(
                {"index":0,"code":"progress:2:pace","radio":"Разброс измеренного темпа — 1.01 сек."},
                {"index":1,"code":"progress:2:fuel","radio":"Измеренный расход — 1.08 кг на круг."}))
            selected=backend._active_client().choose(decision,timeout=120.)
            if (not isinstance(selected,Assessment) or selected.index not in (0,1)
                    or selected.check not in permitted_checks(decision.choices[selected.index]["code"])):
                raise RuntimeError("Unexpected structured model response")
            print("ARE_STRUCTURED_PRACTICE_ASSESSMENT_PASS",flush=True)
            h={"id":"H0","parameter":"front_anti_roll_bar","direction":"decrease",
                "directional_allowed":True,"region_m":[200,250],"phase":"cornering","sector":1,
                "primary_metric":"steering_demand","guard_metric":"rear_yaw",
                "observation":"Steering demand rises with no matching yaw response.",
                "evidence":[{"id":f"H0E{i}","lap":i+2,"distance_m":200,
                    "metrics":{"steering_demand":.7,"rear_yaw":.02,"speed_kph":140},"traffic":"clear"}
                    for i in range(3)],
                "alternatives":[{"id":"H0A0","text":"Different driving line"}],
                "test_id":"H0T","test_ids":["H0T","repeat_line"]}
            deep=Decision(("engineering-qualification",),{"stage":1,"focus":"balance",
                "measured_laps":[],"analysis_hypotheses":[h]},())
            result=backend._active_client().choose(deep,timeout=120.)
            if not isinstance(result,EngineeringAssessment):
                raise RuntimeError("Deep engineering response missing")
            validate_engineering(result,(h,))
            print("ARE_ENGINEERING_ASSESSMENT_PASS",flush=True)
            print("ARE_MANAGED_AI_COMPONENT_PASS",flush=True)
        except BaseException:
            output.flush()
            try:
                with log.open("rb") as read:
                    read.seek(max(0,log.stat().st_size-12000))
                    print(read.read().decode("utf-8","replace"),flush=True)
            except OSError:
                pass
            raise
        finally:
            backend.close()
    # No runtime, model or logs are uploaded/distributed by this workflow.


if __name__=="__main__":
    main()
