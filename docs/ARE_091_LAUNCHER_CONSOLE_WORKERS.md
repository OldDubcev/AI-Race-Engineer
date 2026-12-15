# BUGARE #14 — консольные окна дочерних процессов Launcher

**16.12.2026, исходники для будущего maintenance Launcher.** Не означает, что опубликованный 1.8.2 изменён или что все вспышки воспроизведены.

## Аудит путей запуска

- `client/update_center.py:run_gh()` **уже** передаёт `CREATE_NO_WINDOW` для `gh.exe`.
- `client/manager.py:shortcut()` получил `-WindowStyle Hidden` и `CREATE_NO_WINDOW` в PR #122.
- Дополнительно обнаружены другие Windows subprocess без явной защиты: `manager.launch()` запускает приложение; `manager.main.spawn_worker()` создаёт независимый установщик; `update_worker.selftest_manager()` запускает внутренний healthcheck; `update_worker.run()` перезапускает менеджер. Их работа объясняет возможные отдельные окна при обновлении, но **не доказывает первопричину видимых окон при автоматическом startup check**.

## Исправление

Все перечисленные subprocess теперь получают платформозависимый `CREATE_NO_WINDOW` на Windows (ноль на Linux), без `shell=True` и изменения stdio протокола; GUI/status и фактические процессы работают как прежде. Никакие настоящие Desktop/AppData данные тесты не трогают. Проверяется Windows subprocess flags для запуска приложения, async updater, selftest и перезапуска после завершения.

**Остаток #14:** реальная диагностика process tree на чистом Windows с Launcher версии, содержащей fix, автообновлением и ручным восстановлением ярлыка. Если вспышка остаётся, определить точный EXE/родительский PID до дополнительных исправлений. Не закрывать #14 по одному CI.

## Gates

- [ ] Linux/Windows units, frozen smoke, main CI PASS.
- [ ] Новая отдельно номерованная frozen версия Launcher и реальная Windows QA.
- [ ] Не менять подписанные версии и не публиковать новую 1.8.2 под старым тегом.

Связи: [#14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14), [#39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39), [#51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51), [#117](https://github.com/OldDubcev/AI-Race-Engineer/issues/117).
