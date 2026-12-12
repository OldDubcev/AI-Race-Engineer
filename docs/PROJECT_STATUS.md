# AI Race Engineer — инженерный статус

Последнее обновление: 2026-12-12.

## Принято пользователем (Windows 11)

- AI Race Engineer **v0.4.0**: 7/7 пользовательских пунктов приёмки.
- Version Manager **1.3**: часть принятой v0.4.0.
- Version Manager **1.2** + v0.3.0 Acceptance Build 4: 5/5 пользовательских пунктов.
- Version Manager **1.1** + Acceptance Build 3: 8/8 пользовательских пунктов.

## В разработке

- Online Update Center: read-only preview VM 1.4 существует локально, но не опубликован и не установлен; private-репозиторий требует авторизации, online installation отключена.
- Strategy Intelligence: прогноз пит-стопа, SC/VSC, обработка flashback и уверенность расчётов требуют дополнительных тестов.
- Replay UX: интерактивная шкала событий, карточки гонок, горячие клавиши и адаптивная раскладка не завершены.
- Автономный голосовой инженер Владимир, профили, память, поддержка всего гоночного уикенда — проектные цели, **не реализованы**.

## Правила разработки

1. Нельзя описывать идею как реализованную функцию.
2. Нельзя заявлять успешный тест без фактического запуска.
3. Нельзя выдумывать телеметрию.
4. Не жертвовать стабильностью ради фич.
5. Stable только после согласованных испытаний.
6. Ошибки должны быть видны пользователю и пригодны для диагностики.
7. Данные и резервные копии важнее удобства установки.
8. Не требовать изучения кода для понимания ошибок.
9. История пилота независима от версии приложения.
10. Согласованное решение переходит в работу в рамках текущего ответа, но работа не продолжается сама между сообщениями.
11. Номер версии отражает понятные изменения продукта.

**Privacy:** в репозиторий не загружать записи гонок, SQLite, личные профили, диагностические пакеты с приватными данными и ключи.

## GitHub updater milestone — 2026-12-12

- Подтверждён GitHub доступ на чтение и запись; репозиторий Private.
- В `updater/private_releases.py` добавлен **только read-only** прототип проверки релизов приватного репозитория через локальный GitHub CLI. Не скачивает и не устанавливает пакеты.
- В `tests/test_private_releases.py` добавлены изолированные mock-тесты; создан `.github/workflows/tests.yml` для Windows и Linux. В момент записи CI запущен, результат ещё не подтверждён.
- Реальная авторизация Windows через `gh auth login`, проверка подписей, скачивание, автоустановка и обновление самого менеджера ещё не реализованы/не проверены.
- Принятая пользователем версия приложения **v0.4.0** не изменена.

## Guarded code installer prototype — 2026-12-12

- Published `updater/safe_install.py` and `tests/test_safe_install.py`.
- The installer rechecks the signed manifest and the immutable ZIP contents, acquires the same `manager.lock` used by the currently accepted Version Manager, registers version code in `versions/`, and can atomically change `active-version.txt` only with an explicit compatibility allowlist.
- Keeps old code intact for manual rollback; creates an update-history checkpoint before activating; tested simulated errors, corrupt signatures, repeated installs, a lock conflict, and a user data sentinel.
- Tests use temporary directories and **ephemeral test-only signing keys**. No production signing key or real GitHub Release exists.
- NOT integrated into the user's Version Manager, NOT used on the user's actual Windows installation. The existing Version Manager 1.3 does not know future version tags, so activation must remain disabled until a compatible manager version is released and tested.
- A direct legacy `race.py` process can bypass the current lock. Full active-session protection, signed production release, self-update, startup health-check and Windows end-to-end testing against real private Releases remain open.
- CI for this change was started; any prior red builds and follow-up commits must be checked before declaring success.

## Auto Update 1.5: generated acceptance bootstrap (2026-12-12)

- В каталоге дистрибутива подготовлен пакет установки Version Manager 1.5, с отдельным независимым установщиком, цифровой подписью релизов Ed25519, приватным GitHub CLI, контролем SHA-256, переключением `active-version.txt` и откатом. **Не установлен на Windows пользователя.**
- Встроен однократный сценарий `INSTALL_AUTOUPDATE.bat`: обновить только менеджер с сохранением v0.4.0, войти в GitHub, создать private Actions secret, опубликовать только проверенные исходники одним атомарным коммитом и инициировать первый релиз `v0.4.1`.
- Рабочий GitHub Actions workflow [Signed AI Race Engineer Release](../.github/workflows/publish-release.yml) активен, но **реального релиза ещё нет** и секрет подписи не настроен до первого запуска пользователя.
- Локальные тесты (Linux): 18/18 проверок, имитация подписи/загрузки/установки/отката/неизменности Data; тест сборщика подписанного пакета; тест обновления Version Manager 1.5 в изолированном каталоге. Реальная Windows/GitHub end-to-end проверка **ещё ожидает пользователя**.
- Начальная версия приложения остаётся 0.4.0; тестовый патч 0.4.1 меняет номер версии и инфраструктуру менеджера, но не стратегические алгоритмы.
- Вход в ChatGPT GitHub и Windows `gh auth login` независимы. Не просить у пользователя личные токены или ключи; private signing key отправляется только из локального настроечного скрипта в секрет GitHub Actions.
- Риск: резкое выключение компьютера во время записи нескольких файлов менеджера пока не имеет полностью транзакционного восстановления после перезапуска; онлайн-установка является **Acceptance Preview**, не Stable.
