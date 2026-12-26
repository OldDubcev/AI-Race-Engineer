# AI Race Engineer

Гоночный инженер для EA Sports F1 25 (включая сезонный пакет 2026), Windows 11 и PS5/PS5 Pro. Проект в разработке до целевой v1.0.

**Стабильная поставка:** [ARE v0.9.3](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3) · [AI Race Launcher 2.0.1](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1) · Voice Engine Руслан 1.0.0.
[Подписанное обновление и откат — PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51106019219) · [Публикация — PASS](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/51108718245). Дополнительная оценка радиосвязи в реальной гонке после релиза.

## Установка и первое подключение

1. Скачайте полный `AI-Race-Launcher-v2.0.1-Windows.zip` из [релиза Launcher](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/launcher-v2.0.1), распакуйте целиком и запустите EXE. Если Launcher уже установлен, используйте его для обновления ARE до 0.9.3.
2. Альтернатива — полный `AI-Race-Engineer-v0.9.3-Windows-portable.zip` из [релиза ARE](https://github.com/OldDubcev/AI-Race-Engineer/releases/tag/v0.9.3); не извлекайте только EXE без остальных файлов.
3. Выберите/создайте профиль в ARE. На PS5 **в настройках телеметрии самой игры F1 25** включите отправку UDP, укажите локальный IP-адрес Windows-ПК с ARE и порт `20777`. В приложении ARE отдельно настраивать UDP не требуется: оно автоматически принимает телеметрию на порту `20777`. Не запускайте второй приёмник того же потока. При отсутствии данных LIVE честно показывает ожидание/потерю связи.
4. Ruslan 1.0.0 в Launcher-поставке загружается ARE один раз (~157 МБ), затем работает офлайн; portable содержит голос. Во время подготовки явно обозначен мужской Windows fallback. Аудио воспроизводит ПК, не сама PS5.

Профили и записи хранятся в `%LOCALAPPDATA%\AI Race Engineer\Data`; старые существующие корни 0.9.0 не мигрируют молча. Не удаляйте пользовательские данные для обновления. Пакеты приложения и компонента проверяются по подписанным метаданным и SHA-256; версии Launcher и ARE независимы.

## Возможности

- **LIVE RACE:** актуальная телеметрия и болид, гоночная обстановка, пелотон, контроль доступности UDP.
- **LIVE ANALYTICS:** проверенные контекстные рекомендации, приоритеты, отмена устаревших сообщений, распознавание Flashback, одностороннее русскоязычное радио Руслан. ERS — тактические подсказки, не чтение процентов.
- **REPLAY STUDIO:** библиотека записей профиля, единственное Flashback-clean воспроизведение, графики/события и журнал последних 500 сформированных реплик радио завершённой сессии. Журнал — текст, не аудиозапись и не гарантия фактической озвучки.
- **Профили и данные:** локальные профили, владение записями, переносимость. Обратная связь: локальная очередь; приватная сетевая отправка ещё в [#102](https://github.com/OldDubcev/AI-Race-Engineer/issues/102).

**Следующий релиз 0.9.4:** [SETUP LAB Foundation (#172)](https://github.com/OldDubcev/AI-Race-Engineer/issues/172) — Data Core, контекст уик-энда, закрытый парк, история и интерфейс. Уникальные конфигурации получают номера SETUP №1, №2 и т. д. в рамках текущего заезда; архивы не влияют на эту нумерацию. Время изменений отображается в минутах и секундах. Рекомендации и A/B — 0.9.5 Intelligence. Имя инженера задаётся в профиле; Руслан — название голосовой модели. Foundation принята владельцем, подписанная поставка готовится: [Data Core](docs/ARE_094_DATA_CORE.md), [Weekend Engineering](docs/ARE_094_WEEKEND_ENGINEERING.md), [SETUP LAB UI](docs/ARE_094_SETUP_LAB_UI.md). В стабильной 0.9.3 SETUP LAB отсутствует. [Утверждённый план релизов](ROADMAP.md).

RACE ANALYTICS (послегоночный брифинг, текстовый Q&A, доказательные переходы) — цель 0.9.6, не готовая функция. Двусторонний голосовой диалог не реализован.

## Разработка

- [Актуальный ROADMAP](ROADMAP.md) · [карта G1–G5](docs/ARE_V1_DEVELOPMENT_ROADMAP_G.md) · [ARE ML LAB](docs/ARE_ML_LAB_ROADMAP.md) ([#168](https://github.com/OldDubcev/AI-Race-Engineer/issues/168), исследование не блокирует v1.0).
- [Документация и история](docs/README.md) · [CHANGELOG](CHANGELOG.md) · [статус проекта](docs/PROJECT_STATUS.md).
- [Открытые Issues](https://github.com/OldDubcev/AI-Race-Engineer/issues) · [политика разработки](docs/DEVELOPMENT_AND_RELEASE_POLICY.md).
- Основной QA-ПК: Intel Core i5-12400, RTX 4060 8 ГБ VRAM, 32 ГБ RAM; HP ProBook 445 G7 / Ryzen 7 4700U / 16 ГБ — дополнительный стенд.
- Автотесты: `python -m unittest discover -s tests -v`; записанная гонка как LIVE: `python ci/replay_radio_093.py path/to/race.sqlite` (локально, без публикации личной телеметрии). [Радио QA](docs/radio-realism-093.md).

Исторические срезы разработки, прежние команды QA, архитектурные решения и старые статусы из [README до ревизии](https://github.com/OldDubcev/AI-Race-Engineer/blob/1522235b507da39407058645ec8b9a43fd8a6450/README.md) сохранены в Git и в тематических документах. Не использовать их как инструкции для установки текущей версии.


0.9.4: [Candidate QA](docs/ARE_094_QA.md) — isolated unsigned build accepted by owner (QA-01–10 PASS), signed publication pending; stable release unchanged until publication.
