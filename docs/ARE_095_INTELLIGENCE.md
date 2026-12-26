# ARE 0.9.5 — SETUP LAB Intelligence

Status: development, **not a release**. [Tracking issue #182](https://github.com/OldDubcev/AI-Race-Engineer/issues/182). Current production ARE 0.9.4;
Launcher 2.0.1 and Ruslan Voice Engine 1.0.0 stay unchanged.
Scope follows the owner-approved ROADMAP and SETUP_ENGINEERING (SE-3–9).
ML LAB remains independent, no new runtime dependency.

## Release blocks

- A — evidence core: owned, Flashback-clean runs; exact setup identity,
  distance alignment, measured coverage and exclusions. Phase classification
  and real-archive/performance calibration remain part of A.
- B — explainable diagnosis and engineering knowledge for 20 controls:
  repeated evidence, plausible alternative causes, tradeoffs, explicit
  uncertainty. No causal claims from wheel slip in unknown wire units.
- C — bounded experiments, A/B and profile-scoped results; match confirmed
  car revision/physics, objective, weather/grip, fuel/compound/age, traffic,
  damage and lap quality. At least several representative laps per variant;
  report sample size and uncertainty, not a universal optimum.
- D — SETUP LAB workflow, practical recommendations and existing LIVE
  ANALYTICS radio. User-confirmed garage availability/limits and step,
  generation-bound permissions rechecked before speaking, no radio on flying
  laps, expiry and deferral. Predicted effects are hypotheses.
- E — pre-qualifying briefing, integration and single consolidated physical
  QA, Windows EXE, signed install/rollback. No new full-length test races
  required just to iterate the evidence core.

## A1 implementation

The existing clean Data Core now exposes exact observed Session context
and track length only on the relevant packet. RunEvidenceCollector streams
bounded batches on the existing authorized worker. It records an observed
lap transition, time, setup content identity, fuel/tyre context, 50 m distance
bins (one sample/bin, no interpolation), source sequences and explicit
exclusion codes. Owner mismatch, forged fact provenance, stale channels,
mixed setup, invalid lap, pit, safety car, damage, ambiguous traffic,
weather changes, missing context and incomplete coverage fail closed.
A chronology seam discards the in-progress lap; a final partial lap is not
invented. Same-UID context changes clear cached setup and evidence state.

Distance/TTL/traffic/coverage thresholds are provisional conservative
engineering defaults, not verified F1 physics. Adjacent gap absence does not
establish a clear track; even positive gaps cannot rule out lapped traffic.
Eligibility is only a prefilter for later matching, not proof of a fair A/B
test. The descriptive tempo summary does not judge setup effectiveness.
No recommendations, radio, new persistence, user-facing UI or live hook yet.

Local audit of the owner's existing 2026 race archive: the first 12,000 raw
packets contain Car Setups (#5), Motion Ex (#13), and the relevant Lap,
Car Telemetry, Status, Damage and Session packets. This confirms availability
in that bounded sample only, not completeness/eligibility of the whole race.
No raw recording or personal telemetry leaves the local workspace.
Practice-mode evidence/permissions and full real replay runs are still gates.
