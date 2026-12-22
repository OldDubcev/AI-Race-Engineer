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

## Offline neural voice candidate
Piper 1.9.2 (pinned Windows wheel and source SHA256) and Dmitri medium (pinned HF revision/model SHA256) run as a separate frozen process. Sources: https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md and https://huggingface.co/rhasspy/piper-voices/tree/0ca208afc2a2ee102b1e961e72e0a7e4907be3d0/ru/ru_RU/dmitri/medium. The model card identifies the Russian single-speaker model and CC0 dataset. Candidate pack includes upstream source archive, provenance/build recipe and dependency notices; distribution in signed production release remains a separate review.
- Worker warms once on a background thread; only radio text is passed over local anonymous pipes. No microphone, HTTP server or runtime network.
- Generate WAV in memory, then revalidate current race state/3–5 s TTL before explicit playback. An urgent message, mute, flashback, profile switch or disconnect cancels playback; interrupted neural worker restarts when needed, without replaying the old message.
- The GUI indicates Dmitri, model loading, or Windows fallback. No female-voice fallback. Candidate package contains the model/runtime; source-only app with no companion pack uses male Windows SAPI.
- `ci/voice_pack/build_windows_piper.py` builds and exercises the frozen worker with two original Russian phrases on Windows CI. It collects synthesis time and WAV samples without requiring an audio device.
- Unit tests exercise actual subprocess pipes using a synthetic worker, expiry after synthesis, cancellation, priority and model-process reuse. Real audio-device output and naturalness are still to be checked, not asserted by headless CI.
- The candidate archive is larger because it contains the neural runtime/model/source. Retention reduced to 5 days to limit artifact storage; no paid services or runners are introduced.

### Experienced engineer tone (candidate)
Keep the same Russian Dmitri neural model following positive owner feedback. The default profile lowers the PCM playback rate to 93% (about -1.26 semitones), adds gentle low-mid body around 300 Hz, and smooths high peaks without clipping or artificial noise. The slightly slower cadence and final WAV duration are measured after processing. Live IPC and the three listening samples share this exact code path. No new runtime dependency or network access; freshness/interrupt rules are unchanged. PCM regression tests cover pitch, duration, body, high-frequency retention, clipping, silence and invalid audio. Tone maturity and real audio playback require owner listening acceptance. The separate `ARE-093-Voice-Samples` CI artifact avoids downloading the full app just to audition the voice.

### Second tone refinement — less nasal (candidate)
Owner accepted the natural neural synthesis but requested a more masculine, less nasal sound. Retain the 93% playback rate, move the body boost lower (180 Hz), apply a -5.5 dB broad peaking EQ at 1050 Hz before playback-rate change, and add +1.5 dB presence around 3200 Hz for consonants. Slightly tighten the speech cadence. The filters are deterministic PCM processing, with no external packages and fresh state per utterance; final duration and freshness gating are preserved. Automated tests verify attenuation across the nasal band and preserved highs, not subjective voice gender or perceived nasal quality. Same three comparison phrases, pending owner listening.
