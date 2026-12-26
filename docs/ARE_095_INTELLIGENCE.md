# ARE 0.9.5 — SETUP LAB Intelligence

Status: development, **not a release**. [Tracking issue #182](https://github.com/OldDubcev/AI-Race-Engineer/issues/182). Current production ARE 0.9.4;
Launcher 2.0.1 and Ruslan Voice Engine 1.0.0 stay unchanged.
Scope follows the owner-approved ROADMAP and SETUP_ENGINEERING (SE-3–9).
ML LAB remains independent, no new runtime dependency.

## Release blocks

- A — evidence core: owned, Flashback-clean runs; exact setup identity,
  distance alignment, measured coverage and exclusions. Phase classification
  and real-archive/performance calibration are implemented in A2; practice-specific calibration remains a QA gate.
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


## A2 implementation and local replay calibration

Distance samples carry the actual observed distance and game time plus the
exact retained control, lateral/longitudinal G and optional Motion Ex source
sequences (channel-specific freshness). `setup_corner_phases` classifies
approach braking, turn entry, cornering, turn exit and exit acceleration.
A measured contiguous run of at least two turning 50 m bins requires both
steering and lateral load; split on missing/ambiguous measurements, time gaps
and steering-sign changes. No track corner numbering, inferred apex or
interpolation. Single-bin/small/ambiguous turns remain unclassified.
Unknown wire slip is retained as evidence only, not interpreted as a
percentage or cause. Race observations can calibrate descriptive phase
detection but keep their exclusions. Only three or more distinct consecutive
prefilter-passed laps, same configuration/session/context and tight provisional
fuel/age/wear differences, may produce recurring exact-phase/bin evidence.
Not A/B efficacy, not permission to recommend a change.

The worker selects only relevant facts using an optional Data Core projection;
all retained references, ownership, source checks and chronology seams are
preserved. Other consumers keep the original full fact extraction. Local
developer-only command: `python ci/replay_setup_095.py path/to/race.sqlite`.
Explicit local file, read-only, source fingerprint checked, reports aggregate
counts only. Production must still use its existing profile authorization.

Full replay on the existing owner-provided 2026 race, local development host:
- 1,216,952 retained packet references; 15 Flashback events processed, no
  unresolved rewind or restart; 44,900 discarded rewind references and
  67,250 discarded previous-epoch references.
- 28 completed lap observations, 2,701 measured distance bins, median coverage
  100%; all 2,701 bins have sufficient measured input for phase classification.
- 257 observed phase windows, 1,104 classified bins (130 approach braking,
  216 entry, 409 cornering, 135 turn exit, 214 exit acceleration). The other
  bins are not assigned a corner phase, including straights and ambiguity.
- Zero laps pass the strict practice A/B prefilter (race context and
  ambiguous/close traffic); no recommendation/efficacy claim.
- Original source stat unchanged. First end-to-end A1 pass 276.29 s;
  projected A2 pass 162.92 s (53.84 s index + 109.08 s analysis on the same
  archive; concurrent workload differed, so these are measured observations
  not a controlled performance benchmark). No target PC benchmark yet.
- 26 focused/local regression tests pass; full PR CI pending for A2.
  Actual Phase/window accuracy, thresholds and real practice matching still
  need review on representative footage/FP data. No new full-length race
  requested. Next: B, cautious diagnosis and engineering rules.
