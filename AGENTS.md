# AI Race Engineer — project instructions for coding agents

## Current owner-approved development goal (29.12.2026)

Before making decisions about 0.9.5, read the **target vision and mandatory release gates** at the top of [docs/ARE_095_INTELLIGENCE.md](docs/ARE_095_INTELLIGENCE.md), [tracking issue #182](https://github.com/OldDubcev/AI-Race-Engineer/issues/182) and [Candidate QA](docs/ARE_095_QA.md). The historical implementation sections describe progress, not accepted functionality. [Draft PR #183](https://github.com/OldDubcev/AI-Race-Engineer/pull/183) is the active integration branch.

- 0.9.5 is SETUP LAB Intelligence, an evidence-grounded, proactive LIVE practice engineer: genuine asynchronous local Qwen3 analysis, diagnostic/recommendation coverage for all 20 setup parameters in six groups, precise track/phase context, local traffic, useful non-repeating voice/text advice, memory of hypotheses and automatic assessment of actual setup changes. No fabricated causes, settings, numbers or implemented capabilities; qualify uncertain telemetry.
- A complete LIVE cycle must work without manual archive analysis, with accepted model results and voice verified on the physical target setup. Test all parameters with positive and rejection cases. Do not confuse model ready/CPU smoke/simulated audio with real accepted GPU inference or actual playback.
- Preserve one UDP receiver, existing telemetry/recording/Replay Studio, profile ownership, setup confirmation, Flashback continuity, parc fermé and permission boundaries. Never write game settings automatically or publish user RAW/SQLite telemetry. Run automated regression/CI before asking for consolidated PS5 QA; update README and relevant docs on actual functional changes. Avoid unnecessary intermediate builds/test drives.
- **Do not merge or publish 0.9.5 until all approved release gates are satisfied and the owner explicitly approves release.** Stable ARE 0.9.4, Launcher 2.0.1 and Ruslan Voice Engine 1.0.0 remain unchanged by this vision.
- Keep the approved [roadmap](ROADMAP.md): 0.9.6 RACE ANALYTICS → 0.9.7 Architecture & Performance → 1.0 RC (no new functionality) → 1.0; independent ML LAB is not a release gate.

Re-read the canonical contract when resuming work rather than assuming an older conversation or green CI establishes readiness. The owner-defined engineer name comes from the profile; Ruslan is the voice model only.
