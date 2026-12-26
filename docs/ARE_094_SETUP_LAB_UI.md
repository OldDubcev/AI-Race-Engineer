# 0.9.4 C — SETUP LAB UI

Production route after LIVE ANALYTICS, existing PNG tyre icon and design tokens.
Three internal tabs: current setup (six groups/20 read-only values, bounded
highlight, explicit LIVE vs historical), history (observed live versions plus
user-selected owned completed archives, compare two actual values), weekend
(schedule, current/next stage, observed link status, conservative Parc Fermé).
No invented completion of skipped practices or unlocked sliders. A/B
effectiveness, advice and final recommendation belong to 0.9.5.

Existing host's 500 ms status tick updates an owner-scoped bounded tracker,
including when another page is selected. Only observed snapshots are tracked;
a fleeting value between UI polls may appear only in archive history.
On loss of freshness retained data is historical; generation/session/profile
or source changes clear comparison state. No extra UDP or permanent history
DB. History scans use one feature worker, existing authorized clean cursor
and cache, at most 8 loaded records in memory, no original SQLite writes.
Only a completed-only writer isolated in .pending can coexist with reading
a registered native record; general Replay guard unchanged. Profile switch
revokes worker and clears all data. Missing archive fields remain unknown.
Current-record changes are not proof of garage edits. Actual game menu and
car revision remain unconfirmed. CI and target PC visual/PS5 acceptance
remain required. Icon is a reused bundled tyre PNG, not a new generated asset.

The schedule strip is responsive and uses observed stage codes only. The ledger catalogue is not a certificate of completion for imported or historical QA files; full authorization is checked before any read. Cached results carry source file stat identity and are revoked on file/owner change. Archive worker is covered by a real temporary ProfileStore/SQLite test with cancellation and byte immutability. Live observations are sampled at 500 ms, not all intermediate garage actions.

Display aliases: SETUP №1, №2, … are assigned in first-seen order to distinct content IDs in the active profile runtime (including authorized loaded archives). Returning to the same configuration retains its number in current/history/comparison; simulated and real observations remain separate. Aliases reset on profile reset/switch or application restart; underlying content IDs and recorded timestamps remain unchanged. The history displays elapsed game time as minutes:seconds (e.g. 24:52).
