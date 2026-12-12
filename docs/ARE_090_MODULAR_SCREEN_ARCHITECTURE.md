# ARE 0.9 — modular screen architecture (release prerequisite)

**Date:** 13 December 2026  
**User requirement:** adding a new section or expanding its content must not require changing the application core, legacy `race.py` or copying navigation code. This is a **mandatory architecture acceptance gate** before LIVE/Пелотон integration and before publishing 0.9.0. User-approved visual design remains frozen.

## Existing deficit, confirmed in repository
`app/ui/layout_contract.py` already contains declarative `SECTIONS` with `peloton` and `diagnostics`, but `AppShell090` uses hardcoded `APPROVED_NAV` and duplicates a navigation factory loop. Its screen API `register_screen` only works for sections already in sidebar. That blocks adding future features in independent modules without editing the central shell.

## New extension contract

- `app/ui/section_registry_090.py`: immutable `Section090(key,title,icon,factory,status,required_capabilities)`, validated instance-owned `SectionRegistry090`, and capability-gated `screen_factory`. No Tk imports, UDP sockets, SQLite, global mutable feature instances or user profile reads.
- `AppShell090.add_section(spec, capabilities=...)`: dynamically adds a navigation item and its external PNG icon on the Tk/UI thread; registers the feature's separate factory only when verified capabilities permit it; otherwise leaves the existing truthful unavailable placeholder. Duplicate keys rejected before modifying the UI.
- `AppShell090._mount_nav_section`: shared navigation widget creation for the seven approved defaults and newly registered sections. Does not change the default 7-section visual composition; non-default IDs use existing external graphic until a dedicated new image asset is approved.
- Existing `register_screen`, `unregister_screen`, `select`, `set_source_status`, Replay host lifecycle and approved dashboard work as before.

### How to add a new module (example: Peloton LIVE)

```python
# app/features/peloton_090.py (separate feature module)
import tkinter as tk
from ui.section_registry_090 import Section090

def create_view(parent):
    return tk.Label(parent, text="Пелотон: ожидание проверенных LIVE-пакетов")

def install(shell, capabilities):
    return shell.add_section(
        Section090("peloton", "Пелотон", "overview", create_view,
                   required_capabilities=("verified-live",)),
        capabilities=capabilities)
```

This example **is not a LIVE implementation**. It shows the screen-registration interface. The eventual `PelotonFeature` will subscribe to a central, bounded, readonly, versioned LIVE state API; no per-screen UDP listener, no screen-specific profile access, no Tk work from networking threads, no invented sensor values. The plugin/feature provides its own subviews and presenter. A future dedicated Peloton PNG icon is created as an external asset (not drawn in Tk runtime).

## Architecture rules for 0.9 LIVE restoration
1. Exactly **one** UDP 20777 receiver per running application, owned by a host-level service, not by a screen. Receiver creates snapshots with timestamps, provenance and freshness; a bounded channel updates the Tk thread, with no background `tkinter` calls.
2. **Presentation independent of ingestion:** `LiveTelemetryService` + bounded immutable `LiveSnapshot` + pure feature-specific selectors/presenters. Every feature subscribes to verified domain state; it does not open files/sockets or mutate `ProfileStore`.
3. **Per-feature modules:** Race Control, Peloton, Tyres, Engineer/Strategy and Replay have their own `Section090`, widgets, tests and docs. Their dependencies are explicit. New screens must not require edits to the UDP engine or central UI shell.
4. **Lifecycle:** source LIVE/REPLAY/LOST/WAITING, session identity, current profile and recording ownership are managed centrally; switching source or profile invalidates prior snapshots, cancels asynchronous results and doesn't expose another user's data.
5. **Compatibility:** DO NOT mutate signed legacy `app/race.py`, `app/replay.py`, `app/version.json`; create a dedicated v0.9 entrypoint/package and perform unchanged 0.8 updater/recovery test gates.
6. **Security and honesty:** no invented tyre/sector/gap numbers, no implicit connected state, no simulated LIVE values in production, no unauthenticated dynamic imports or arbitrary module string loaders.

## Tests / gate

`tests/test_090_section_registry.py` adds seven tests: duplicates/invalid keys, optional capabilities, fail-closed feature flag, no direct data/network side effects, actual Windows Tk dynamic mount of the Peloton example, unavailable fallback, existing-section collision. **Not run on user's Windows yet**. Expected complete suite `379` (prior 372 + seven), actual outcome authoritative.

```powershell
git fetch origin
git switch --detach origin/feature/are-090-modular-screen-registry
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_090_section_registry.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Release remains blocked** by #74: real LIVE telemetry, peloton, vehicle state, `strategy.analyse`, recording/writer lifecycle, 0.9 EXE, Launcher, F1 25 Windows smoke, DPI and cloud CI. A functioning registry does not constitute restored LIVE parity.
