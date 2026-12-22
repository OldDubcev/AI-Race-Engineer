# AI Race Engineer — актуальный roadmap

**ARE 0.9.3 · Launcher 2.0.1 · Voice Engine Руслан 1.0.0 (22.12.2026).** Подробные критерии: [G1–G5](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md) и [архитектурный контракт v1.0](docs/ARE_V1_AI_ENGINEER_PRODUCT_ARCHITECTURE.md).

| Этап | Состояние после 0.9.3 |
|---|---|
| G1 | Интегрированная оболочка и профили; финальная регрессия |
| G2 | LIVE/UDP/запись; базовая PS5-приёмка; регрессия |
| G3 | Replay Studio выпущен; evidence seek и финальные проверки впереди |
| G4 | LIVE-часть Analytics Engine выпущена; общий LIVE+REPLAY домен впереди |
| G5 | Голосовой LIVE инженер выпущен; RACE ANALYTICS, Q&A и финальная приёмка впереди |

## Следующие приоритеты
1. **0.9.4 — [SETUP LAB & WEEKEND ENGINEERING (#172)](https://github.com/OldDubcev/AI-Race-Engineer/issues/172)**: подготовка сетапа в практиках, A/B, контекст уик-энда и закрытый парк. [Спецификация](docs/SETUP_ENGINEERING.md). Базовый функционал — цель v1.0.
2. ML-1: исследовать реальные записи F1 25, права и пригодность. [ARE ML LAB](docs/ARE_ML_LAB_ROADMAP.md) — не блокирует v1.0.
3. Общий аналитический домен → RACE ANALYTICS, послегоночный брифинг, Q&A и evidence links.
4. Доработка LIVE по записи и реальной PS5 ([#86](https://github.com/OldDubcev/AI-Race-Engineer/issues/86)).
5. Стабильные имена production-модулей и технический аудит ([#88](https://github.com/OldDubcev/AI-Race-Engineer/issues/88), [#34](https://github.com/OldDubcev/AI-Race-Engineer/issues/34)).
6. Финальная Windows/PS5 QA, безопасное обновление/откат, пользовательское решение о v1.0.

Текущие задачи: [GitHub Issues](https://github.com/OldDubcev/AI-Race-Engineer/issues), [реестр документов](docs/README.md). Односторонняя голосовая связь уже в 0.9.3. Микрофон/двусторонний голос — отдельное будущее решение. Основной QA ПК: i5-12400 / RTX 4060 8 ГБ / 32 ГБ RAM.

[Исторический ROADMAP до ревизии](https://github.com/OldDubcev/AI-Race-Engineer/blob/1522235b507da39407058645ec8b9a43fd8a6450/ROADMAP.md) содержит первоначальные планы и даты, которые больше не являются текущим scope.

Имя инженера задаётся пользователем при создании профиля; Руслан — только голосовая модель. Номера последующих релизов не назначены.
