# 0.9.3 — radio realism iteration (candidate)
Principles: speak only when useful, keep messages short, prioritize urgent race context, and avoid re-reading the steering wheel. Official Formula 1 sources:
- https://www.formula1.com/en/latest/article/the-insiders-guide-to-the-pit-wall.CFwHwjTcLNO5Gf4B3Dy4o
- https://www.formula1.com/en/latest/article/neck-strength-lasers-and-voices-in-drivers-heads-the-incredible-facts-we.7JQUW2jskrwrXxqX3ObjQx.7JQUW2jskrwrXxqX3ObjQx
- https://www.formula1.com/it-IT/latest/article/use-your-head-a-bit-more-relive-the-terse-radio-messages-between-verstappen.2j7fFfxfs3bqOFCaVbmGOx
- https://www.formula1.com/nl-NL/latest/article/mercedes-already-working-on-fix-for-radio-problem-that-led-to-sakhir-pit.3Gm01wYnJR56DWsrP1hwc
UDP reference: https://forums.ea.com/blog/f1-games-game-info-hub-en/ea-sports%E2%84%A2-f1%C2%AE25-2026-season-pack-udp-specification/12187347

## Repeatable QA
Run `python ci/replay_radio_093.py path/to/race.sqlite` locally. The script replays packets, not previously computed snapshots. It uses production accumulator, per-channel fact adapters, race context and conversation. Virtual time is 250 ms; stdout is JSON; no audio, source modification, or network. A full race was iterated several times; native rewind recognition and no audible connection churn were verified. Raw private recordings must not be added to GitHub. Focused regression tests: `python -m unittest discover -s tests -p test_093_radio_conversation.py -v`.

## Limits
Local deterministic rules, not a fully calculated race strategy. Wear threshold and 3-lap trend are heuristic guidance; current pit/SC status prevents overtaking calls, and peer lap time is a bounded measured comparison, not a guaranteed green-lap pace estimate. Pit completion uses game's counter plus exit status, not decoded standalone pit-stop timing. Male Russian SAPI is required for voice; sound quality and latency need a Windows device test. Natural neural TTS and archived transcript persistence remain separate candidate work. No paid API, release or signing step.

## ERS tactical iteration
- Build for attack when charge is low, a car ahead is within striking distance but not immediately alongside, and rear gap allows preparation.
- Preserve energy for defence when the rear gap demonstrably contracts over several seconds. A stable gap alone cannot justify saying the rival is closing.
- If the battery is charged and the car ahead is close, the radio can suggest using Overtake Mode on a straight **if available**. A follow-up may refer to a recently suggested build plan, provided position/continuity still match.
- No deployment advice during pit/SC, missing or stale facts, or rain for the attack-ready call. Shared 130–240 s cooldown with a bounded follow-up exception; no raw battery percentages in speech. Advice is revalidated against live state before playback. The replay report includes measured values, not just generated text.
- The 2026 Season Pack uses a detection line for Overtake Mode; a current gap alone does not establish entitlement. See https://www.ea.com/sports/news/f1-25-2026-season-pack-tips-and-tricks. Thresholds are heuristics, not an optimal lap-specific energy strategy, and no claim is made that Overtake Mode is definitely unlocked.
