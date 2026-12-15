# Architecture + CI audit, phase 2 (15 December 2026)

Status: **source-level inspection and first CI change proposed; performance and full-system audit NOT complete**. Tracking: [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34), [#91](https://github.com/OldDubcev/AI-Race-Engineer/issues/91), [#92](https://github.com/OldDubcev/AI-Race-Engineer/issues/92), [#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88). Reference: [phase 1](ARCHITECTURE_AUDIT_ARE_090_PHASE1.md).

## AS-IS: verified source observations

- `app/race.py`: Tk UI, F1 packet decoding, field aggregation and Replay/controller behavior coexist. This is structural coupling, **not proof of a user-observed stall**. Do not rewrite the working v0.9.0 entrypoint merely for cleanliness.
- `app/replay.py:load`: materializes `snapshots` from SQLite before optionally rebuilding the Flashback-clean timeline from `packets`. Memory grows with recording length. A synthetic Replay benchmark already exists at `benchmarks/benchmark_replay_090.py`; it does **not** measure clean Flashback performance, full process RSS or physical PS5 data.
- `ci/run_windows_unit_isolated.py`: each test module runs in an independent subprocess to mitigate Tk interpreter finalizer crashes. All modules still run; the existing `#92` root cause is not proven solved.
- `.github/workflows/tests.yml`: previously ignored Markdown/documentation PRs, conflicting with later plans to require stable unit checks. Frozen Windows packaging on every ready PR is expensive; only changes consisting exclusively of `*.md`/`*.mdx` should omit the EXE job. Changes to release acceptance JSON, code, workflows or other files must **not** count as documentation-only.
- `.github/workflows/are-090-g2-qa.yml`, `are-090-preview.yml` and `are-090-candidate-smoke.yml` have independent Windows packaging suites, while `tests.yml` can also build legacy portable EXEs. These are **potentially overlapping**; exact historic run counts and timing have not yet been reconstructed. Do not delete a specialized smoke gate without a coverage matrix.
- `README.md`: top-of-file Launcher 1.8.2 description still claimed preparation even after the published signed release and owner-confirmed Windows launch. Corrected in this proposed PR.

## First CI patch in this PR

1. Unconditionally run the `unit` matrix for PRs, including documentation-only diffs, so a configured required check cannot be absent solely because of `paths-ignore`.
2. Add a small fail-closed `scope` job that diffs the actual PR base/head SHAs. A successfully computed list containing **only Markdown** files skips the legacy portable EXE job. Non-Markdown paths (including `docs/ARE_090_RELEASE_ACCEPTANCE.json`), failures to classify, manual runs and non-draft code PRs retain normal frozen packaging behavior. Draft PRs still get both full unit suites.
3. Preserve all existing Windows/Linux unit tests, independent specialized workflows, release signing, actual published Launcher 1.8.2 and v0.9.0 tags.

This only changes CI behavior on an **unmerged review branch**. A successful workflow YAML parse, Linux+Windows unit checks and branch-protection status names must be verified before merge; no CI PASS is asserted until the jobs finish.

## Next audit work (not yet implemented)

| Stage | Evidence required | Decision gate |
| --- | --- | --- |
| CI inventory | Count job runs and build minutes for ordinary PR, docs PR, manual release; map triggered path filters, status names, duplicate smoke and release gates | Consolidate redundant builds only after covering all unique signed/frozen/UDP paths |
| Tk / lifecycle | Reproduce `#92` in Windows focused unit suite; identify actual ownership/GC fault; monitor cleanup | Do not hide failures via ignored tests |
| Replay / SQLite | Repeated median/p95 of `library`, `load(clean=True)`, seek, max RSS, large encrypted/clean archived cases with synthetic Flashback and owner-approved anonymized real capture | Tune indexes/streaming only if regression tests and comparison show measurable value |
| UDP LIVE | Single receiver ownership, packet freshness/loss, bounded UI work queue, memory + UI stall under simulation and physical PS5 | Do not add a second socket or use Replay completion as live-data source |
| Launcher / storage / security | Validate 1.8.2 frozen runtime dependency probes, signed update/rollback, profile ZIP import, error privacy, crash/power-loss isolation | No release without Windows packaged proof and non-destructive pilot data QA |
| v1.0 boundaries | Stable domain names replacing `*_090`, shared Telemetry / Session / Analytics / AI Engineer and evidence-linked Replay navigation | Dedicated small PR after baseline; no blind mass rename |

**Repro / verification checklist:** check that a Markdown-only PR runs `unit (ubuntu-latest)` + `unit (windows-latest)` but skips legacy `Portable EXE build smoke (PR only)`; a non-draft source PR runs all three; manual dispatch retains packaging; a release acceptance JSON PR is classified non-doc. Ensure no mandatory required status is configured to require an intentionally skipped conditional job (branch protection review is part of #91).

## Explicit scope

No application runtime, GUI, telemetry, replay data, database schemas, profile formats, binaries, version numbers, signed assets, releases or tags are changed in this PR. Performance improvements are **not claimed** without before/after data. Keep #34 OPEN until the evidence-based audit is complete.
