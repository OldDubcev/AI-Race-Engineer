# Аудит открытых GitHub Issues — 12 декабря 2026

**Проект:** AI Race Engineer. **Выполнено:** ревизия всех 25 открытых на момент начала Issue. **Итог:** закрыто 5; остаются открытыми 20. Статусы исправленных и/или выпущенных функций не считать автоматически подтверждёнными без проверки пользовательской приёмки.

## Закрытые в ходе ревизии

| Issue | Итог | Основание |
|---|---|---|
| [FEAT-003 #15](https://github.com/OldDubcev/AI-Race-Engineer/issues/15) | COMPLETED | В ARE 0.8.4 реализованы Win+Shift+S → Ctrl+V, превью/удаление, очередь и приватная загрузка; пользователь E02–E06 PASS, unit tests `tests/test_bug_report_pipeline.py` |
| [FEAT-006 #26](https://github.com/OldDubcev/AI-Race-Engineer/issues/26) | COMPLETED | Последний завершённый круг в LIVE/Replay; пользователь B01–B05 PASS и unit tests `tests/test_qol_084.py` |
| [FEAT-009 #29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29) | COMPLETED | **Только ограниченный визуальный polish** ARE 0.8.4, пользователь F01–F02 PASS; **полный редизайн остаётся FEAT-012 #41** |
| [FEAT-005 #25](https://github.com/OldDubcev/AI-Race-Engineer/issues/25) | NOT PLANNED (superseded) | Закладки выпущены в ARE 0.8.4, но пользователь не хочет их развивать и не проходил C01–C05. Удаление UI/совместимость ZIP планируются в FEAT-013 #44. Это **не признание полной приёмки** |
| [REPORT #42](https://github.com/OldDubcev/AI-Race-Engineer/issues/42) | NOT PLANNED (test only) | Тест отправки, не обнаруженная ошибка; BUG-код не присваивать |

## Сохранены открытыми — не доказана полная реализация/приёмка

| Issue | Причина |
|---|---|
| [FEAT-004 #19](https://github.com/OldDubcev/AI-Race-Engineer/issues/19) | Есть безопасный preview и 32 типовых события, пользователь E07/E08 PASS, однако требуемый подробный технический контекст исключения/короткий очищенный stack trace и предметный контекст ошибок пока не подтверждены в `app/diagnostics.py`. Исходный scope шире реализованного |
| [FEAT-007 #27](https://github.com/OldDubcev/AI-Race-Engineer/issues/27) | UDP health есть в `app/qol.py`, но A02–A05 N/A в пользовательской приёмке, реальная проверка жизненного цикла LIVE/REPLAY ещё нужна |
| [FEAT-008 #28](https://github.com/OldDubcev/AI-Race-Engineer/issues/28) | Метаданные библиотеки внедрены в код, но D01–D03 N/A, проверка большой библиотеки и точности данных не завершена |
| [FEAT-010 #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30), [BUG-017 #37](https://github.com/OldDubcev/AI-Race-Engineer/issues/37), [BUG-018 #51](https://github.com/OldDubcev/AI-Race-Engineer/issues/51) | F03/F04/G05 FAIL по бренду, иконкам и ярлыку; нельзя закрывать по наличию ICO/CI metadata |
| [BUG #39](https://github.com/OldDubcev/AI-Race-Engineer/issues/39) | Launcher 1.8.1 действительно позволил пользователю перейти на ARE 0.8.4 (подтверждено). Однако в Issue остались не проверенными все сценарии transactional rollback/interrupted update и требования UI; оставить открытым до закрытия gate или сузить документированно |
| [BUG-012 #14](https://github.com/OldDubcev/AI-Race-Engineer/issues/14) | E01 FAIL, пользователь продолжает видеть консоль |
| [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23) | Frozen Launcher EXE self-update **не реализован** |
| [RELEASE #31](https://github.com/OldDubcev/AI-Race-Engineer/issues/31) | Релиз 0.8.4 опубликован, но пользовательская приёмка 23 PASS / 5 FAIL / 15 N/A не полностью закрыта |

## Остаются открытыми по назначению — план, а не реализация

- [FEAT-011 #34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34) — архитектурный аудит.
- [FEAT-012 #41](https://github.com/OldDubcev/AI-Race-Engineer/issues/41) — полноценный редизайн.
- [FEAT-013 #44](https://github.com/OldDubcev/AI-Race-Engineer/issues/44) — удаление ручных закладок из UI, без утраты записей/ZIP.
- [FEAT-014 #45](https://github.com/OldDubcev/AI-Race-Engineer/issues/45), [FEAT-015 #46](https://github.com/OldDubcev/AI-Race-Engineer/issues/46), [FEAT-016 #47](https://github.com/OldDubcev/AI-Race-Engineer/issues/47), [FEAT-017 #48](https://github.com/OldDubcev/AI-Race-Engineer/issues/48), [FEAT-018 #49](https://github.com/OldDubcev/AI-Race-Engineer/issues/49) — согласованные новые функции ARE 0.9.0.
- [BUG-016 #43](https://github.com/OldDubcev/AI-Race-Engineer/issues/43) — неконтекстная надпись при отправке отчёта.
- [RELEASE #50](https://github.com/OldDubcev/AI-Race-Engineer/issues/50) — отслеживание планируемой ARE 0.9.0.

**Общий статус:** никаких изменений кода ARE/Launcher, app/version.json, подписанных manifest, данных/исторических версий, тегов или релизов. Правило: «в коде и CI» ≠ «полная приёмка на пользовательском Windows».
