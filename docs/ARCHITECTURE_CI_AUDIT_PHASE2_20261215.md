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

1. Unconditionally trigger the existing `unit` matrix on PRs, including Markdown-only diffs, so required checks are not absent just because of `paths-ignore`.
2. **No EXE job scope refactor is shipped in this PR.** A first implementation was rejected by GitHub at workflow-configuration time (zero jobs). It has been removed from the final diff. Controlled change-classification plus skip logic will be separately validated and reviewed, with release JSON never classified as Markdown-only.
3. Preserve existing Windows/Linux tests, specialist QA workflows, signing, releases and `main`.

**Trade-off:** a non-draft Markdown-only PR currently also runs the existing portable EXE smoke. This is known overhead, accepted temporarily to avoid false required-check failures while the EXE gating design is refined.

This branch is unmerged. The initial Draft head passed Linux/Windows unit CI #695; the non-draft Windows portable packaging gate must pass on the final head before merge. Required status names / branch protection remain subject to #91.

## Evidence from GitHub Actions history (not estimated costs)

For the same PR head `hotfix/are-091-frozen-launcher-imports-20261215` on 15 Dec 2026, GitHub recorded the following separate checks:

| Run | Workflow | Recorded result | Unique concern |
| --- | --- | --- | --- |
| [49617560901](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49617560901) | G3 Windows QA | SUCCESS | Real Tk + SQLite + UDP and graceful shutdown |
| [49617560906](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49617560906) | Visual Preview | SUCCESS | Verified PNG and preview UDP/frozen behavior |
| [49617560914](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49617560914) | Candidate Smoke | FAILURE | Candidate installer / actual frozen and Launcher integration |
| [49617560915](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49617560915) | No verified run | NOT EVIDENCE | Do not infer an additional job from sequence numbers |

The main unit workflow is also present on that PR (e.g. [#680](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/49617561015), SUCCESS). This is **four distinct workflows**, but not proof that any of the four can be removed: specialized release checks cover different behaviors. This historical comparison is a bounded example, not a complete billing or runner-minute inventory.

## Scope-router prototype (not wired into Actions)

`ci/ci_change_scope.py` classifies the fixed-SHA Git diff in a separate process with no shell command interpolation. It accepts **only a non-empty set of exclusively `.md`/`.mdx` changed paths** as Markdown-only; an empty diff, failed git command, unsafe path or any JSON (including release-acceptance JSON) requires frozen packaging. `tests/test_ci_change_scope.py` exercises each rule. The classifier passed the complete Linux/Windows unit suite in CI #695 and the ready-for-review packaged smoke in #696. A separate follow-up PR proposes wiring it into `tests.yml`; it is **not deployed until that PR passes**.

The follow-up PR wires the classifier into a dedicated 3-minute Linux scope job and retains the same unit check names and signed release jobs. Avoid adding costly redundant checks just to validate Markdown classification: use isolated unit tests first, then verify one docs-only PR and one source-change PR.

## Next audit work (not yet implemented)

| Stage | Evidence required | Decision gate |
| --- | --- | --- |
| CI inventory | Count job runs and build minutes for ordinary PR, docs PR, manual release; map triggered path filters, status names, duplicate smoke and release gates | Consolidate redundant builds only after covering all unique signed/frozen/UDP paths |
| Tk / lifecycle | Reproduce `#92` in Windows focused unit suite; identify actual ownership/GC fault; monitor cleanup | Do not hide failures via ignored tests |
| Replay / SQLite | Repeated median/p95 of `library`, `load(clean=True)`, seek, max RSS, large encrypted/clean archived cases with synthetic Flashback and owner-approved anonymized real capture | Tune indexes/streaming only if regression tests and comparison show measurable value |
| UDP LIVE | Single receiver ownership, packet freshness/loss, bounded UI work queue, memory + UI stall under simulation and physical PS5 | Do not add a second socket or use Replay completion as live-data source |
| Launcher / storage / security | Validate 1.8.2 frozen runtime dependency probes, signed update/rollback, profile ZIP import, error privacy, crash/power-loss isolation | No release without Windows packaged proof and non-destructive pilot data QA |
| v1.0 boundaries | Stable domain names replacing `*_090`, shared Telemetry / Session / Analytics / AI Engineer and evidence-linked Replay navigation | Dedicated small PR after baseline; no blind mass rename |

**Verification checklist:** confirm `unit (ubuntu-latest)` and `unit (windows-latest)` both run for this PR; verify current portable EXE behavior is unchanged; inspect exact status names before enabling branch protection. A future docs-only PR should trigger unit checks as expected.

## Explicit scope

No application runtime, GUI, telemetry, replay data, database schemas, profile formats, binaries, version numbers, signed assets, releases or tags are changed in this PR. Performance improvements are **not claimed** without before/after data. Keep #34 OPEN until the evidence-based audit is complete.

## CI scope gating, phase 2 proposal

The `scope` job checks out complete Git history and compares the pull request's fixed base/head SHAs with `ci/ci_change_scope.py`. The Python script only emits `frozen_needed=false` for a nonempty, exclusively Markdown set; missing commits or unexpected paths produce `true`. Manual dispatch always builds the portable Windows EXE; a non-draft code PR builds it; Draft PRs continue full Linux/Windows units but no portable EXE. `unit (ubuntu-latest)` and `unit (windows-latest)` remain independent of the scope result.

Future manual acceptance still must verify a ready Markdown-only PR skips portable EXE while emitting both required unit statuses; release acceptance JSON must **not** skip. This scope gate does not disable G3 QA, Visual Preview, Candidate Smoke or any signed release workflow. Actual savings must be measured from later Actions history, not presumed.
