# Launcher 2.0 — approved design, implementation candidate

**Status:** development branch / PR, no production release, no installer or binary asset published. Source of truth is the owner-approved mockup dated 17 Dec 2026, not the legacy Launcher 1.8.4 Tk widgets. Future release needs image-by-image Windows review.

## Existing signed services reused
- Signed manager source in LOCALAPPDATA is loaded in non-main mode, preserving existing verified launch/archived launch, release notes, file diagnostics, restore shortcut, schema-safe promotion and app update_worker.
- Public binary updater is reused: Ed25519 signed release index, consent, whole ZIP, healthcheck, side-by-side Launcher, controlled backup.
- The single button \`Проверить все обновления\` calls both providers asynchronously. Independent states: unknown, checking, current, available, error. Never show "Установлены актуальные версии" until BOTH providers succeed.
- App and Launcher remain independent. The app remains ARE 0.9.0 as installed; label is NOT hard-coded to 0.9.0 in the product UI.
- All dialogs and popup confirmations must run on Tk's main thread. Heavy I/O runs in a worker.
- Archived app remains isolated; no silent promotions and no deletion of recordings, profiles or app archives.

## Original graphics (NOT programmatically drawn)
- \`assets/launcher2/visuals.zip\`: binary archive containing **ImageGen-created** \`logo_are.png\` (transparent brand logo), \`flag_art.webp\` and \`circuit_art.webp\` (cropped ImageGen racetrack artwork).
- SHA-256 pinned in \`release/launcher-200.json\`. Build and runtime must reject missing or corrupted artwork. No external fonts or runtime graphic downloads.
- Tk Canvas handles layout/hitboxes only. The graphic identity and photographic background are actual packaged images, not Python-drawn imitation.

## Candidate and acceptance gates
- [x] Independent 2.0.0 frozen identity/metadata contract; compatibility path keeps 1.8.4 unchanged.
- [x] First real visual shell: brand, race artwork, installed version, launch action, one unified update check and two independent statuses, collapsible tools.
- [x] Signed manager adapter without modifying existing Ed25519 packages or user Data.
- [x] Original graphic assets packaged and pinned by hash.
- [ ] Full Linux/Windows CI and exact frozen Windows GUI probe on this PR.
- [ ] Real production-signed ARE 0.9.0 startup and real 1.8.4→2.0.0 signed upgrade/rollback tests.
- [ ] Side-by-side visual comparison with approved mockup at Windows 100%, 125%, 150% DPI; keyboard/mouse and narrow screen tests; optimize for owner acceptance.
- [ ] Complete release publishing workflow and immutable signed Windows zip **only after owner Windows visual approval and validated binary self-upgrade**.

**Never publish automatically on this PR.** Launcher v1.8.4 remains the only accepted production Launcher.

### Дизайнерские иконки
Добавлен отдельный PNG-атлас `assets/launcher2/icons.png`: 13 графических пиктограмм (запуск, обновление, статус, настройки, инструменты, архив, диагностика, журнал, восстановление, экспорт, совместимая версия, отдельный запуск, ярлык). Иконки извлечены из сгенерированного ImageGen-артворка и упакованы как **настоящий графический файл**; программно пиктограммы не рисуются. SHA-256 прикреплён к контракту сборки 2.0.0. Это устраняет проблему отсутствующих символов Segoe UI из первой Windows-превью.

### Цикл визуальной QA
Windows CI визуально обнаружил и помог исправить обрезку первого кадра при масштабировании, отсутствующие Segoe UI пиктограммы и наложение художественных иконок на текст главных кнопок. Фирменные пиктограммы теперь строго слева от подписи и загружаются из PNG-атласа. Диагностика и отдельный запуск архивной версии переданы в worker thread, чтобы не блокировать новый GUI. Кнопка настроек в шапке открывает дополнительные инструменты.
