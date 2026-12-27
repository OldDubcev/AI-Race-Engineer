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
from local_engineer_ai import Decision


def main():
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
            # CI hosted Windows has no physical RTX 4060 qualification.
            # A longer CPU smoke request verifies the actual structured API;
            # production still uses the original 2-second deadline/fallback.
            decision=Decision(("qualification",),{"stage":1,"focus":"balance"},(
                {"index":0,"code":"steering_response","radio":"Проверим баланс."},
                {"index":1,"code":"rear_wear","radio":"Проверим шины."}))
            selected=backend._active_client().choose(decision,timeout=120.)
            if selected not in (0,1):
                raise RuntimeError("Unexpected model response")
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
