# AI Race Engineer 0.9.0 — real PS5 acceptance (2026-12-15)

**Status:** 28/28 manual QA checks PASS, reported by product owner on Windows 11 with F1 25 on PS5. This is a user acceptance record, not a signed release or Launcher compatibility certificate.

## Scenario
- Candidate: unsigned isolated 0.9.0 Windows artifact from GitHub Actions run 49508458819, commit `a6650f14c8395d7dbe03919e1b6bc993c047fd05`.
- Grand Prix: Austria / Red Bull Ring, 5 laps, clear weather, no qualifying.
- Live UDP telemetry: enabled on PS5, delivered to Windows port 20777; speed and live values updated.
- Flashback: used once on lap 3; LIVE continued normally.
- Race completed normally, classification/results screen reached, 20–30 seconds additional wait.
- Completed recording appeared in the application's library rather than remaining only in `.pending`.
- Replay Studio: recording opened, telemetry visible, seeking both directions worked, Flashback segment played, closing and reopening succeeded.
- UI navigation and normal application shutdown succeeded; installed 0.8.4 remained untouched.
- User-reported errors: none. All 28 checklist items passed.

## Release boundary
This establishes real-console acceptance of the core LIVE -> completed recording -> Replay flow on the isolated candidate. It **does not** validate a signed 0.9.0 production package, migration or update through Launcher 1.8.1, rollback, feedback delivery, or the release manifest. Those remain independent release gates under `docs/DEVELOPMENT_AND_RELEASE_POLICY.md`.

**Do not tag, merge, or publish a production release solely on the strength of this acceptance record.**
