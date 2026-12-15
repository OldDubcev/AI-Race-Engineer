# ARE 0.9 candidate bootstrap — границы безопасности (15.12.2026)

**Не релиз. Не устанавливать поверх 0.8.4.** Отдельный `app/production_bootstrap_090.py` — первый production-oriented кандидат без QA toolbar/CLI и без автоматического CI-профиля. Он намеренно отказывается запускаться, пока `app/version.json` содержит 0.8.4. Нельзя менять версию метаданных только ради обхода этого ограничения.

## Почему отдельный модуль
`app/entrypoint_090.py` и `ci/g2_qa_app_090.py` — проверенные изолированные QA инструменты, требующие QA flags и показывающие QA-markers. Нельзя механически снимать их защиту ради релиза.

## Временный pre-release storage
`storage.py` при импорте создаёт каталог `LOCALAPPDATA/AI Race Engineer/Data/recordings`. Теперь `storage.py` не создаёт каталог при импорте, а bootstrap **до импортов** устанавливает отдельный `ARE_DATA_ROOT` в `%LOCALAPPDATA%/AI Race Engineer 0.9/AI Race Engineer/Data`. `storage.py`, `profiles.py` и `bug_reports.py` используют этот явный путь, не меняя системную `LOCALAPPDATA`. Без `ARE_DATA_ROOT` сохраняются исходные пути 0.8.4. Это изолирует профиль, отчёты и записи кандидата от установленной 0.8.4. Такая схема — **временная**, не утверждённая политика установки/миграции. Нельзя обещать автоматическое появление старых профилей в 0.9.0.

## Осталось до использования
- [ ] Определить окончательный installed data root, migration/rollback, backup, launcher ownership; согласовать с владельцем.
- [x] Убрать import-time side effect из `storage.py`; добавить явный `ARE_DATA_ROOT` для storage/feedback с неизменным fallback 0.8.4.\n- [ ] Проверить все оставшиеся пути I/O и перейти от process-wide `ARE_DATA_ROOT` к объекту конфигурации при необходимости.
- [ ] Настроить отдельную Windows PyInstaller production build и проверку состава пакета. QA PyInstaller build **не переименовывать** в релиз.
- [ ] Уточнить lifecycle LIVE, записи, Replay и обработку ошибок старта/выхода на реальном Windows.
- [ ] Протестировать UI, профиль, feedback и реальные PS5 пакеты; проверить frozen EXE и Launcher.
- [ ] Обновить manifest/хэши только после утверждённого состава 0.9.0 и явной приёмки.
- [ ] Провести Linux/Windows CI. Добавленные тесты `tests/test_production_bootstrap_090.py` проверяют лишь version gate и путь, не интеграцию.

См. [минимальный контракт](ARE_090_MINIMUM_RELEASE_SCOPE.md) и [аудит](ARE_090_PRE_RELEASE_CODE_AUDIT_2026-12-15.md).
