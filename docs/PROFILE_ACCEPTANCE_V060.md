# v0.6.0 — Windows acceptance checklist

**Status:** acceptance candidate. Windows 11 user validation pending. Designed to take ~10 minutes and reuse existing telemetry; **no new full Grand Prix required**.

1. Close engineer and Version Manager. Update via the normal signed GitHub button to **v0.6.0**. Verify title and app version. If installation fails, do not delete Data; use Version Manager's rollback.
2. On first app start, create a new human pilot profile (for example **Никита**) and personal engineer (**Владимир**). Pick a style and continue. Check the header shows both names. This is profile owner identity, not the current F1 driver.
3. Open Replay: personal list is empty because existing Bahrain/Antonelli recordings are **unassigned**. Press **Показать Legacy**; verify they appear labelled **НЕ ПРИВЯЗАНО**. Open Bahrain, seek lap 17 and 27; check Verstappen label, replay controls, and tyre/fuel analytics.
4. With no active UDP recording, click **Сменить профиль**, create a second person (e.g. **Олег**) with a different engineer (**Алекс**). Personal Replay list must be empty by default and must not show the first pilot's records. An optional Legacy toggle only shows old, clearly unassigned data.
5. Change the second engineer's name or style; switch to the first profile and verify Vladimir's name/settings are unchanged. Restart the application: saved profiles must remain, with the last selected one available.
6. In Replay, confirm the strategy text starts with the **selected engineer's name** (and does not always say Vladimir). When UI is resized on the test laptop, the profile switcher and navigation remain usable, no critical buttons disappear.
7. Close the app and check the legacy Bahrain/Antonelli SQLite files still exist unchanged. Optional: one short PS5 free practice with the selected profile, then restart under the second profile and confirm the new private session appears **only** for the original human profile. No need to run an entire GP.
8. Test the Version Manager rollback to v0.5.2 **only after saving a copy of Data**. The older version will not know about the new registry; it must not delete it. Reinstall v0.6.0 and verify profiles are restored.

**Hard stop:** any missing old race, wrong new recording owner, shared private recordings, missing/suddenly reset profile, or broken signed update/rollback. Save a diagnostic report and return to accepted v0.5.2.

**Known limits:** exporting/importing personal profiles and binding legacy races are **v0.7.0 goals**. This release adds the common design shell, not a finished replacement for the inner Live/Peloton/Analytics/Replay screen layouts. Voices, local LLM, memory and R&D still do not work.

**Status distinction:** automated Windows/Linux unit tests verify code/ownership and updater; actual GUI and PS5/UDP smoke need the user.
