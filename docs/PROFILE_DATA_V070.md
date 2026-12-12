## v0.7.4 candidate: selected Replay export and bounded archive work

- **Экспорт выбранной гонки ZIP** uses Replay selector, not most recently viewed recording. When no recording selected, control disabled. Original SQLite untouched; ZIP written atomically.
- Profile manager automatically pauses playback before opening, reducing competition between Replay and backup/compression. Replay resumes via manual Play.
- Streaming compression reports actual processed MiB, still uses ZIP compression level 1 and existing per-recording SHA-256 integrity checks. SQLite online backup has a two-minute callback-based safety timeout if a live writer prevents progress.
- Profile ZIP remains are-profile-v2 with pilot/engineer metadata, title and owned recordings. Long-term AI memory is future functionality.

# v0.7.0 — Safe Profile Data & Migration

**Status:** implementation in PR #6; automated and user acceptance results are tracked separately. No personal telemetry is committed to this repository.

## Principles

1. **One human UUID is the owner, not the in-game F1 driver.**
2. No implicit auto-assignment by Verstappen, Antonelli, team, timestamp, or car number.
3. **Legacy stays in `Data/recordings`**, byte-for-byte unchanged. Ownership is a small new row in the local `Data/registry.sqlite` table `legacy_assignments`, with SHA-256 and profile UUID.
4. The Replay selector shows current pilot's native sessions **plus that pilot's explicitly attached Legacy records**. Unassigned Legacy is opt-in. Files assigned to other pilots are inaccessible via the Replay browser.
5. The user can explicitly attach **and detach** an existing Legacy session with a confirmation dialog. Detach never deletes the file or its contents.
6. A deleted pilot's assigned Legacy is **reserved for the same UUID** by `legacy_reserved`; it cannot be claimed by another pilot. Recovery restores assignments as well as native sessions. Tombstone format 2 refuses unsafe restore in an older v0.6.1 binary.
7. Import/export is always local and offline. No email, password, cloud or paid service.

## Profile archive format

A profile ZIP includes `manifest.json` with `format: are-profile-v1`, unambiguous `profile_id` and `engineer_id`, immutable metadata of recorded sessions, and a list of validated `recordings/0000.sqlite` entries. Each entry has size and SHA-256. Every database is exported with the SQLite backup API, which preserves a **consistent logical copy** including committed WAL content.

The current limits are **400 recordings**, **1 GiB per database** and **5 GiB expanded overall**. Archive files are not encrypted; the user must store them carefully. SHA-256 checks protect integrity against accidental damage but are **not a digital signature against malicious rewriting of an entire ZIP**. No arbitrary paths, links, duplicate ZIP names, other extensions or unrecognized SQLite database schemas are accepted.

### Import modes

- **Preserve original UUID** — fresh Windows installation; must not conflict with any active or deleted profile or leftover on-disk files.
- **Copy as new pilot** — new profile UUID and engineer UUID; keeps the same names but independent identity, new session IDs.
- **Merge with same UUID** — explicit, engineer ID must also match; names never suffice. Existing SQLite is never overwritten; stable session IDs and content checks help skip duplicates. Different content for the same session ID is an error.

Files are fully staged and validated before the profile registry is changed. New destination files are created only after preflight, and registry writes occur in one transaction. If a normal exception happens during import, freshly created destination files and registry changes are rolled back; original files never change. An unexpected power loss may leave orphan/staging files — they are never automatically deleted by guessing. If found, import refuses conflicting paths and the user can export/diagnose/recover them explicitly.

**What an archive does not include:** other users' data, all-unassigned Legacy races, original game save files, GPU models, cached application releases or paid account credentials. For full disaster recovery, back up the entire `Data` folder separately.

## v0.7.3 candidate: independent profile titles and Replay responsiveness

- Separate **profile title** from **human pilot name** and engineer name. Store optional profile_titles in the registry; old profiles default to pilot name, all UUIDs stay unchanged. Do not infer game-driver identity from the profile title.
- Export format **are-profile-v2** adds `profile_title` to manifest; imported v1 archives remain supported and default title to pilot name. New v2 ZIPs are not necessarily readable by old v0.7.2 applications.
- Main Replay load and ZIP operations (Replay / Legacy import-export) reuse the Tk-safe worker/progress modal. Only UI thread updates widgets.
- Current package includes pilot and engineer metadata and all owned/attached recordings, **not an engineer advice log or long-term AI memory**, which does not yet exist. Do not misrepresent the ZIP as containing those future features.

## v0.7.2 candidate: transfer responsiveness and profile clarity

- Personal ZIP export/import use a worker thread and a modal stage dialog with an indeterminate progressbar, not a fictional percentage. The Tk thread only polls a queue; no Tk calls from the worker.
- ZIP compression level 1 replaces level 4 (potential CPU gain, possibly larger archive); actual user dataset performance is not yet benchmarked. ZIP format `are-profile-v1` and per-recording SHA-256 remain unchanged.
- Imported copies receive a unique display name and new UUID. Additional optional `profile_metadata` table holds import/update/original creation timestamps in registry schema 1. Old active profiles are not automatically renamed; the profile UI supports safe renaming without changing IDs.
- Created/imported/modified details and abbreviated UUID are visible in garage, while the full UUID is still authoritative for merge/ownership.

## UX

In Replay:
- **Закрепить Legacy за пилотом** — select unassigned race, confirm correct profile, attach.
- **Открепить Legacy** — remove ownership (returns to unassigned Legacy).
- **Экспорт/Импорт только Legacy** — old common-archive tools, clearly distinguished from personal profile backup.

In the pre-session garage («Ваш гараж / Профили»), **Экспорт выбранного профиля ZIP** exports the selected pilot and owned races (including attached Legacy); **Импорт профиля ZIP** opens the preview and UUID policy chooser. Both actions are colocated as of the proposed v0.7.1 UI patch; in the published v0.7.0, export was in Replay and import was also available in the garage. Import remains available even with no profiles, before game UDP starts. Thus a user can restore identity on a clean Windows PC without creating a dummy pilot.

## Regression and Windows acceptance

- Legacy Bahrain and Antonelli must remain unmodified in place before, during and after assignment.
- Attach Bahrain to A, leave Antonelli unassigned. B must never see A's Bahrain record in his Replay or be able to claim it.
- Detach and reattach before final migration.
- Export A, import into an isolated copy of the Data environment with original UUID, engineer, native + attached Legacy.
- Import the same ZIP again using `merge`, verify zero extra sessions; import as `copy`, verify independent profile and no overwritten files.
- Reject corrupted ZIP/hash, traversal, missing DB, duplicate session UUID different content, invalid sqlite, interrupted import. Ensure all pre-existing bytes unchanged.
- Delete A after assigning Legacy, verify its records become reserved, not unassigned to another pilot; restore A with the original engineer and recording ownership.
- Check Replay 17th/27th Bahrain laps, filtered Flashback timeline, strategy values, signed online v0.6.1 → v0.7.0 upgrade and safe rollback. When using an older release, **do not restore post-migration deleted profiles there**, as only v0.7.0 understands snapshot format 2.

## Scope deliberately excluded

Car R&D/game-context inference, full FP setup lab, permanent deletion of personal telemetry, cloud sync, encryption, AI memory, additional voice and complete redesign of LIVE/Replay inside panels. The next visual stages remain unchanged.

*DREAM TEAM ENGINEERING — In data we trust.*
