> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](README.md) · [Current release status](PROJECT_STATUS.md).

# Production release preparation — ARE 0.9.0

This release procedure is deliberately **manual** and **disabled for current
v0.8.4**. Production v0.8.4 and Launcher 1.8.1 remain intact.

## Workflow boundary
- Legacy \`.github/workflows/publish-release.yml\` is kept for historical
  v0.8.x packaging, but may be invoked only manually. It must not be used
  for 0.9.x and cannot run automatically on a 0.9 version.json push.
- \`.github/workflows/publish-release-090.yml\` is the only approved
  publication mechanism for compact 0.9.0. It is manual-only and requires
  \`main\`, exact version \`0.9.0\`, accepted compact scope evidence, source
  hashes, finished release notes and green Windows/Linux tests.
- The production EXE is packaged from \`production_bootstrap_090.py\`,
  never \`ci/g2_qa_app_090.py\` or the unsigned Candidate tool.
- Source updater ZIP and manifest are Ed25519-signed with the existing
  GitHub Actions secret; the private key is never written to Git.
- The independent Launcher 1.8.1 **is not rebuilt or renamed** for app 0.9.0.
  It remains downloadable from the existing v0.8.4 release and installs
  signed 0.9.0 source through its existing update mechanism.
- The Windows portable EXE is unsigned by Authenticode, as with 0.8.x.
- Checksummed files are downloaded into the publisher and published only
  after the signature job and portable Windows job have succeeded.
- Publication refuses overwriting an existing \`v0.9.0\` tag/release.

## Outstanding conditions — no premature acceptance
The branch currently retains \`app/version.json\` for signed v0.8.4. Do NOT
write v0.9.0 metadata or claim completion until the owner-approved compact
scope has evidence for production profiles, PS5 LIVE, recording,
minimal Replay, signed Launcher install and rollback, Windows acceptance,
CI and source ownership. Only then create reviewed metadata, release notes
and \`docs/ARE_090_RELEASE_ACCEPTANCE.json\` from real evidence.

The 28/28 real PS5 pass certifies the prior isolated QA candidate, not the
newly assembled signed application package. Existing user data and the
Bahrain recording must not be silently migrated or deleted.

## Feedback decision for 0.9.0 (15 Dec 2026)

Owner explicitly deferred private feedback delivery until after 0.9.0:
[Issue #102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102).
Release contract is now `ARE-0.9.0-compact-v2-feedback-deferred`; nine
core gates are mandatory. The 0.9 process must refuse transmitting any
report or attachment to the public repository, while local offline report
storage remains usable. No feedback network acceptance evidence is required
for publication, and no document may claim remote feedback works.
All other signed-release and Windows/PS5 acceptance requirements remain.


## Immutable baseline release packaging (15 Dec 2026)

The production 0.9.0 packager no longer requires overwriting
app/version.json with metadata incompatible with historical signed 0.8.4
tests. Instead, ci/stage_release_manifest_090.py enumerates **all**
allowlisted 0.9 modules and verifies unchanged original 0.8.4 source hashes;
ci/preflight_release_090.py rejects missing or unverified acceptance,
unfinished release notes and every incorrect checksum. Only after passing does
it stage a temporary v0.9 metadata file under ignored out/release-090/.
ci/build_windows_release_090.py embeds this file into the production EXE.
ci/build_release.py accepts this staging **only** via the explicit
ARE_RELEASE_090_STAGED=1 environment variable of the manual 0.9
signing job; the published v0.8.4 pathway remains unchanged. This is not
a waiver for genuine Ed25519 signing, Windows installation or rollback
acceptance, and does not create acceptance evidence.


## Mandatory compatibility bridge for already-published Launcher 1.8.1

The real signed v0.8.4 update worker (as shipped in the existing installed
Launcher) hardcodes \`entry == "race.py"\`. It CANNOT natively install a 0.9
bundle declaring entry \`production_bootstrap_090.py\`: it will reject
the new installed version before switching. A newly rebuilt unsigned Launcher
smoke never proves compatibility with the previously published binary.

To preserve a **one-step update from installed v0.8.4**, the approved 0.9
signed bundle contains a deliberately tiny, reviewed compatibility entry:
\`ci/release090_legacy_entry.py\` is substituted as \`race.py\` **only inside
the v0.9 signed source ZIP**. It delegates to real
\`production_bootstrap_090.main\`, and the signed v0.9 version.json declares
\`launcher_entry="race.py"\` and the shim's exact SHA-256. The original
tracked signed 0.8.4 \`app/race.py\` is NEVER changed.
The newer verified worker handles both approved v0.9 entrypoints for already
installed and current versions, allowing rollback without data mutation.

CI must also validate the **actual published v0.8.4 Launcher executable** from
official GitHub Release assets with a verified SHA-256, rather than only
rebuilding Launcher 1.8.1 from current source. A production-signed package,
its real upgrade, data-preserving rollback, and final user acceptance are
still independent release gates. This bridge does not waive them.


## Mandatory production-signature acceptance before GitHub Release

The manual \`publish-release-090.yml\` workflow now has a dedicated Windows
\`signed-install\` job. **After** the production Actions signing job creates
the authentic Ed25519-signed 0.9 source bundle, the job downloads that exact
signed artifact and verifies the signature with the tracked production
public key (not a disposable test key). It checks out the **published**
\`v0.8.4\` source and uses its original update_worker.py to install the new
0.9 bridge in an isolated temporary installation, launches
\`race.py --healthcheck\`, then calls the signed new updater's rollback to
v0.8.4. It asserts the old manager source modules and Data sentinel were
unchanged. No real user AppData is used or modified. Failure prevents the
\`publish\` job from running at all through
\`needs: [verify, windows, sign, signed-install]\`.

The earlier test-key signature/rollback in Candidate Frozen Smoke proves
compatibility with the published v0.8.4 update worker, but **does not**
replace this required real production-signed Windows check. Neither these
checks nor the planned publication job have yet confirmed a release without
a successful Actions run: acceptance must reference the actual CI result.


## Owner-approved integration and conditional one-shot publication

The nine compact core gates now have a concrete, source-linked acceptance
record \`docs/ARE_090_RELEASE_ACCEPTANCE.json\`. Its signed-update evidence
clearly distinguishes the successful **test-key** v0.8.4 updater integration
smoke from the not-yet-executed **production** signature.

The production release workflow triggers on a reviewed **push to main
containing the acceptance record**, or an explicit manual workflow_dispatch.
All jobs refuse to publish if acceptance is missing/incorrect, source hashes
change, notes are incomplete, the production Ed25519 secret is invalid, the
real Windows production EXE fails smoke, or the real production-signed upgrade
and rollback job fails. The signed-install job must complete successfully
BEFORE the publish job. The existing \`v0.9.0\` release cannot be overwritten.

The source of the approved acceptance is the owner's 28/28 Windows/PS5 QA
plus green Linux/Windows unit, Windows QA, independent frozen published
Launcher smoke and actual old v0.8.4 updater test-key signed install/rollback.
No fake production signature or retrospective green job has been claimed.
