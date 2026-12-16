# AI Race Launcher 1.8.3 — self-update foundation, release gates

**Status 16.12.2026:** [Launcher v1.8.3 officially published](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.3), after real signed Windows candidate and production-key Ed25519 verification PASS. User acceptance of the new manual check and a real 1.8.3→2.0 update remains outstanding; NARE-0023 is still OPEN. ARE 0.9.0, profiles, telemetry recordings and immutable Launcher 1.8.2 remain untouched.

## Release sequence
1. Launcher 1.8.3: secure binary self-update + BUGARE #14/#37/#39/#51/#125,
   with existing UI retained. Full Launcher 2.0 redesign follows only AFTER 1.8.3.
2. Launcher 2.0: modern main page, unified check for app and binary updates,
   advanced tools, responsive UI — NARE-0127. Does not block 1.8.3.

## Critical limitation
Already published Launcher 1.8.2 has NO self-update code. Initial migration to
1.8.3 requires **one manual installation of a complete frozen onedir ZIP**.
Future binary updates can only become automatic after the new code is shipped.

## Binary authentication
Launcher release must have exactly:
- \`AI-Race-Launcher-vX.Y.Z-Windows.zip\`
- \`launcher-release.json\` with \`{signed:{schema,product,tag,filename,sha256,size,key_id,platform,notes},signature}\`.

Ed25519 verifies \`b"ARE-LAUNCHER-BINARY-v1\\x00" + json.dumps(signed,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")\`.
Version/tag/platform, file size and SHA-256 bind the complete onedir ZIP.
The public key is embedded in the **frozen EXE**, not obtained from GitHub
or writable AppData. Domain-separated signatures prevent confusion with
signed application source update envelopes. Publishing a .sha256 alone is
not proof of origin. Do not claim Windows Authenticode signing.

The release private key is read from the protected Actions secret only by
the release signer; never ship it in repo, a log, test artifact, or release.

## Installation design
- Separate public Launcher Releases tags \`launcher-vX.Y.Z\`, not ARE \`v0.9.x\` tags.
- Anonymous HTTPS allowed for PUBLIC GitHub release assets; do not require
  GitHub CLI user authentication for launcher binary updates.
- Before consent: bounded check and verify signed manifest. After consent:
  download full ZIP, check signed SHA/size, reject traversal/symlinks/duplicate
  names/ZIP bombs, stage under
  \`%LOCALAPPDATA%/AI Race Engineer/launcher-runtimes/launcher-vX.Y.Z\`.
- Never overwrite a running EXE. Stage *side by side*, perform frozen EXE
  healthcheck before updating any shortcuts or launching it, keep older runtime.
- Activation/shortcut switch MUST be explicitly user-approved and transactional:
  preserve old shortcut, verify new target, restore on failure; no user Data or
  active ARE app version changes. Interruption and antivirus lock must recover.
- An automatic check is NOT an automatic installation. Network failure cannot
  prevent offline app launch; no unexpected console windows.

## Implementation and QA gates
- [x] Signed binary manifest parser and separate Ed25519 domain.
- [x] Strict public GitHub release filters, independent from app version.
- [x] Authenticated ZIP validation and side-by-side runtime staging library.
- [x] Unit tests with synthetic private key; no user files or external network.
- [x] Added separate frozen-host update-check helper: no startup blocking, signed
      manifest verification before opt-in dialog, no manager source mutation.
      CI synthetic host contract exists, real GUI acceptance still required.
- [x] Added user-consented Windows shortcut-switch implementation with old .lnk
      backup, read-back and in-process error rollback; no EXE overwrite.
- [ ] Prove interruption recovery, antivirus locks, shortcut rollback and
      GUI relaunch using actual frozen 1.8.3 Windows EXE.
- [x] Add dedicated Linux/Windows cryptography and 1.8.3 frozen-build QA
      workflow (still needs PASS on final HEAD).
- [x] Package complete ZIP, healthcheck with real signed 0.9, verify signed
      metadata using Actions signing key only during approved release workflow.
- [ ] Full Linux/Windows unit CI, Windows frozen EXE smoke, clean/old install,
      bad signature, interrupted update, antivirus lock, offline and user QA.
- [x] Publish new immutable [launcher-v1.8.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v1.8.3) using the protected successful signed-candidate workflow after owner approved completing the 1.8.3 release.
- [ ] Only close NARE-0023 after confirmed self-update 1.8.3→later version.


### Финальный CI-кандидат 1.8.3
- Однократно при объединении защищённого workflow в `main` запускается сборка **подписанного** Windows-кандидата, независимо от релиза приложения; обычные PR не получают production signing secret.
- Windows сборка тестируется вместе с **реально опубликованным и подписанным ARE v0.9.0**, включая замороженный host, manager healthcheck, imports/UI, отсутствие изменения синтетической пользовательской записи.
- Candidate подписывается рабочим Ed25519 release key в изолированном CI, проверяется на Windows и доступен **только как GitHub Actions artifact**. Workflow по-прежнему НЕ создаёт GitHub Release, не переписывает старые релизы.
- Публикация `launcher-v1.8.3` и закрытие #23 только после результатов финального CI и владельческой Windows QA; автоматическое обновление 1.8.3→2.0 проверяется отдельно.


### Одно активное и одно резервное поколение Launcher
Начиная с 1.8.3 встроенный host добавляет в существующий signed-manager UI собственную кнопку **«Проверить обновления Launcher»**. Проверка не требует GitHub CLI и в ручном режиме явно показывает «актуальная версия» либо «проверка недоступна». Заголовок без версии, вспомогательная строка отражает frozen-версию 1.8.3. Файлы уже подписанного ARE 0.9 manager.py не модифицируются.

Для управляемых signed runtime в `launcher-runtimes` после успешного старта нового основного окна выполняется cleanup: **текущий + ближайший предыдущий**. Удаление разрешено исключительно у каталогов с безопасным каноническим именем и маркером установленной подписанной версии, записанным после healthcheck. Внешние/вручную распакованные папки, более новые ожидающие проверки, версии ARE/профили/SQLite и исполняемый EXE не удаляются. Антивирусный lock оставляет прошлый каталог до следующей попытки. Таким образом «максимум 2 версии» — цель для управляемого кэша, а не разрешение удалять любые файлы пользователя.
