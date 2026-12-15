# ARE 0.9.0 — предрелизный технический аудит, этап 1
Дата: 15.12.2026. **Статус: статический аудит с подтверждёнными по исходникам находками; НЕ полный построчный аудит и НЕ тестовый PASS.** Ветка: `feature/are-090-race-control-peloton-fidelity`. База: `main`. Сравнение на момент проверки: 516 commits ahead, 169 изменённых путей (52 app, 15 ci, 56 tests, 26 docs). Источник: GitHub compare + прямое чтение указанных файлов. Не изменять production и не удалять исходники до доказанной неиспользуемости.

## P0 — подтверждённые расхождения с утверждённым release contract
**A01 — Release guard блокирует новый scope по отменённым условиям.** `ci/guard_090_release.py:12-14,35-60`: `GATES` требует `P01_P16_parity`, `G3_replay_strategy`, `G4_windows_ux`, `G5_signed_launcher_update`; `required` включает `race.py`, `replay.py`, `strategy.py` и др. Это явно расходится с решением владельца 15.12.2026: полная parity 0.8.4 отменена, самообновление frozen Launcher EXE не включено, стратегия/полная аналитика отложены. **Исправить guard fail-closed** под новый контракт: Launcher, профили, feedback, LIVE, автозапись, базовый Replay, Windows/PS5 QA и явная приёмка. Не ослаблять требование доказательств и подписи.

**A02 — текущий app entrypoint остаётся QA-only, а не выпускным.** `app/entrypoint_090.py:17-53` требует `--g1-acceptance --data-root`, разрешает только специально названный QA каталог и запрещает установленный Data. `run():56-73,109-147` подменяет LOCALAPPDATA для QA, использует надписи `G1 ИНТЕГРАЦИЯ`, `G3 QA · НЕ РЕЛИЗ`; LIVE запускается только с `--g2-live`. `ci/build_windows_g2_qa_090.py:1-46` собирает unsigned `AI Race Engineer G3 QA` из `ci/g2_qa_app_090.py`. **Нужен отдельный проверенный production launch/build path**, без QA-маркеров и с корректным выбором реального каталога, не просто снятие защит с QA entrypoint. Пока нельзя считать это готовым релизным EXE.

**A03 — недостоверность завершения/потери записи требует отдельной регрессии.** `app/recording_sink_090.py:139-165` удаляет staging .pending при discard; `:169-215` требует строгую terminal evidence, а не только SEND; `app/production_live_090.py:55-98` сохраняет ownership SQLite worker. По пользовательскому Bahrain QA завершённая гонка ранее оставалась в .pending; источник подтверждает риск несоответствия сигналов завершения, **но не доказывает, что баг сохраняется в текущем SHA**. До релиза провести реальный PS5 finish test, сценарии RCWN/CHQF/SEND/FinalClassification, graceful exit, crash и backup эталонной записи; не удалять .pending как «мусор» до проверки.

## P1 — важные улучшения с проверкой до правки
**A04 — legacy adapter не является автоматически мусором.** `app/ui/legacy_actions_port_090.py:11-12,48-115` вызывает реальный `ui.onboarding.choose_profile` и `ui.bug_report.show_report_dialog`; оба обязательны по новому контракту. Сохранить до наличия равноценной замены; проверить callback rollback и ownership при переключении профиля.

**A05 — технические Preview и G-обвязка.** `ci/preview_live_090.py`, `ci/preview_owned_replay_090.py`, `ci/preview_dashboard_090.py`, `ci/g2_qa_app_090.py`, `ci/build_windows_preview_090.py`, `ci/build_windows_g2_qa_090.py` — не включать в пользовательскую поставку. Они могут оставаться в репозитории как тестовые инструменты, если явно изолированы. Проверить PyInstaller includes/hidden imports и отсутствие QA-состояний в production.

**A06 — версионные имена `*_090.py` и множественные слои Replay.** По compare выявлены `app/ui/replay_transport_090.py`, `replay_clean_transport_090.py`, `replay_session_090.py`, `owned_replay_host_090.py`, `replay_player_090.py`, `replay_readonly_090.py`, `replay_studio_layout_090.py`. Наличие нескольких модулей **не доказывает дублирование**; построить import/call graph, измерить ownership и затем решать. Массовое переименование перед 0.9.0 без функционального основания запрещено.

**A07 — потенциальная проблема восстановления после shutdown failure.** `app/g1_integrated_host_090.py:235-255` вызывает close у screens/live/replay/service/context последовательно и оставляет `_closed=False` при исключении. Намеренно fail-closed при SQLite join; проверить idempotency повторного close, состояние экрана и закрытие потоков. Нужны targeted fault-injection tests.

## P2 — после релиза
- Унификация имён модулей и удаление совместимых алиасов, если подтверждено отсутствуют потребители.
- UI polish сверх согласованного минимального сценария; оптимизация без профиля CPU/памяти/IO.
- Расширенный журнал событий, полная стратегия шин, аналитика и AI — не маскировать под release blockers 0.9.0.

## Не проверено — обязательно до заявления «весь код проверен»
1. Построчный анализ всех 52 app и 56 test файлов; import/call graph и упаковка dependencies.
2. Полные Linux/Windows CI и frozen Windows smoke после исправлений; запуск и время холодного старта на HP ProBook.
3. Профили и форма feedback в реальном EXE, согласие на диагностику, локальная очередь, сетевые ошибки.
4. PS5 F1 25 LIVE → завершение → сохранение → Replay, Flashback, profile switching, reconnect, invalid packets, потери UDP.
5. Размер/содержимое signed production artifact, отсутствие QA assets/diagnostics и исходных секретов.
6. Сверка Launcher update/rollback с реальной установленной версией без требования нового self-update EXE.

## Безопасный порядок
1. Исправить релизный guard и добавить unit tests **без публикации**.
2. Развести production и QA entrypoint/build; smoke CI и осмотр состава пакета.
3. Интеграционные тесты профилей, feedback, LIVE, запись/Replay; fault injection и производительность.
4. Доказательно классифицировать мёртвый код по import graph; удалять только маленькими PR.
5. Windows+PS5 QA и явная приёмка владельца; только потом release candidate.
