# ARE 0.9.5 — SETUP LAB Intelligence

**QA Candidate №39: 8/10 PASS, QA-03 и QA-05 FAIL.** [Корректирующий блок A — Practice Engineering](ARE_095_PRACTICE_BLOCK_A.md): отдельный допуск к диагностическим/экспериментальным вопросам, без ослабления A/B и гаражного gate; [Корректирующий блок B — практика и эксперимент](ARE_095_PRACTICE_BLOCK_B.md): LIVE-цикл однофакторной проверки с инициативным вызовом в боксы, отдельным гаражным допуском, фактическим подтверждением изменения и измеренным итогом реализован. [Корректирующий блок C — Qwen и реальный эксперимент](ARE_095_PRACTICE_BLOCK_C.md): аналитический протокол v3 выбирает задачу B по исходным измерениям и альтернативам, не придумывая чисел; ответы привязаны к текущей серии. Реальная модельная квалификация C в CI пройдена; [корректирующий блок D — программы практик и память](ARE_095_PRACTICE_BLOCK_D.md): отдельные приоритеты FP1/FP2/FP3 и спринта, история измеренных кругов/экспериментов в работающем приложении, новый независимый допуск в каждой сессии, история в Qwen. [Корректирующий блок E — автоматический брифинг](ARE_095_PRACTICE_BLOCK_E.md): измерения FP1–FP3, фактические испытания, восстановление зарегистрированных записей и инициативное радио в гараже перед Q/SQ. [Корректирующий блок F — локализация и полезное радио](ARE_095_PRACTICE_BLOCK_F.md): общий LIVE/Replay-локатор на проверенной раскладке, номера на границах секторов и переходах, точные действия, семантическая дедупликация и русская нормализация речи. [G — единая техническая приёмка](ARE_095_PRACTICE_BLOCK_G.md), [единый живой QA](ARE_095_QA_G.md). До физической приёмки и выполнения release gates релиз заблокирован.


Status: development, **not a release**. [Tracking issue #182](https://github.com/OldDubcev/AI-Race-Engineer/issues/182). Current production ARE 0.9.4;
Launcher 2.0.1 and Ruslan Voice Engine 1.0.0 stay unchanged.
Scope follows the owner-approved ROADMAP and SETUP_ENGINEERING (SE-3–9).
ML LAB remains independent, no new runtime dependency.

## 31.12.2026 — уточнение владельца: сквозная квалификация 20/20

До передачи Candidate недостаточно инженерной базы знаний, матрицы отдельных модельных решений, проверок меню и одного полного теста давления. Каждый из 20 параметров требует проверяемой цепочки: измеренный вопрос → реальная Qwen (выбор из допустимых гипотез) → вызов в бокс → разрешённый гаражный шаг → фактическая flying promotion на synthetic UDP → измеренное сравнение и радио → память; отрицательные сценарии запрещают фиктивное действие или результат. Не вводить квоту экспериментов на практику: инженер выбирает действительно полезное и выполнимое задание. После этой квалификации повторить независимый корпус из пяти практик и брифинг Q1, затем общая приёмка. Физическая приёмка владельцем только после разработческих ворот. См. [поведенческий стенд](ARE_095_BEHAVIORAL_REPLAY.md).

**Candidate №58 (`d159a06`): модельная квалификация 20/20 PASS**, 13/13 синтетических подтверждений возврата исходного значения, 8/8 CI. Реальная Qwen3 на Windows CPU (не RTX benchmark), полный synthetic UDP и имитация исполнения/аудио. Не доказательство физического эффекта и не разрешение на релиз. Синтетический Q1 с памятью FP1–FP3 проходит production-диспетчер радио; полный повтор частного корпуса (3 419 542 пакета, 5/5 инициативных вызовов) и Q1 на его фактической памяти 30 кругов прошли разработческую квалификацию с явной имитацией модели/исполнения/доставки. См. журнал и итог по каждому критерию в поведенческом стенде. Остались повторный CI стенда/документации и единая физическая приёмка; релиз не принят.

## 30.12.2026 — обязательный поведенческий допуск после Candidate №46 (решение владельца)

**NOT READY / release blocker.** Этот раздел имеет приоритет над прежними планами A–G, успешными CI и утверждениями о завершённых блоках. На реальной FP1 в Бахрейне инженер не выполнил основную задачу: ноль вызовов в гараж для эксперимента, повторные контрольные задания и отсутствие своевременного управления запасом топлива. Нельзя считать наличие аналитических функций или зелёный CI подтверждением полезности продукта.

**Замораживаем расширение функциональности и выдачу нового Candidate владельцу до доказанной поведенческой квалификации.** Не начинать ещё один цикл планирования/блоков A–G или повторного полевого QA для поиска уже известных дефектов. Сначала воспроизвести ошибки и исправить их на имеющихся приватных записях.

### Обязательные правила до новой сборки для владельца

1. Последняя реальная FP1 Бахрейна (Candidate №46) — основной неизменяемый регрессионный сценарий. Остальные имеющиеся записи Бахрейна и Венгрии — независимая проверка обобщения; не подгонять правила, пороги или сообщения под одну трассу/запись. Исходные SQLite/RAW не публиковать, не требовать от владельца повторной записи для тех же дефектов.
2. Пропускать исходные UDP через фактический production LIVE-контур на часах записи, включая Flashback, состояние сетапа, планирование, принятие решения и радио. Отдельно проверять фактическую Qwen3 (не только stub, CPU-smoke или выбор из заранее заготовленных ответов); фиксировать принятые/отклонённые ответы и реальные задержки. Имитации допустимы только как явно маркированные дополнительные тесты. Ошибка очистки Replay — блокирующая регрессия, а не повод игнорировать запись.
3. Оценивать решения инженера, а не число сообщений или пройденных unit-тестов:

| Поведенческий критерий | Candidate №46 |
| --- | --- |
| Самостоятельное планирование выезда с целью, ограничением топлива и времени | FAIL |
| Обоснованная инициативная проверка/однофакторный эксперимент по сетапу и своевременный вызов в гараж | FAIL |
| Контроль топлива с прогнозом возможности возвращения и завершения задания | FAIL |
| Разделение фактического завершения круга, игровой валидности, покрытия и пригодности отдельных измерений; работа с локальным трафиком и Flashback | FAIL |
| Конкретные исполнимые действия, номера поворотов при подтверждённой локализации, отсутствие бессмысленных повторов | FAIL |
| Контроль выполнения эксперимента, оценка изменения и передача результата в память уик-энда | Не доказано в этом заезде |

   Не выдумывать причины, настройки или эффект. Отсутствие доказательств улучшения не запрещает планировать контрольный выезд/безопасную проверку; при невозможности числового теста дать понятную альтернативную задачу с условиями и конечной точкой. Для изменённого сетапа и эффекта требуются реальные соответствующие измерения или отдельно маркированный синтетический сценарий; нельзя выдавать контрфактический результат неизменённой записи за наблюдаемый факт.

4. **До передачи Candidate** разработчик предъявляет конкретный хронологический журнал решений исправленного инженера на этой записи: игровой круг/время, основание, предложенное действие, план/запас топлива, состояние эксперимента и фактический исход либо граница доступных доказательств. Сравнить с исходным журналом №46, показать PASS/FAIL по каждому критерию и независимым записям. Фиксировать ограничения (в частности, что архив фиксирован и не выполняет новые команды пилоту); не заменять это числом зелёных тестов.
5. Интеграционный CI, Windows, все прежние release gates и отсутствие регрессий остаются обязательными, но не достаточными. После прохождения поведенческого допуска — единая финальная физическая приёмка владельцем на PS5/целевом ПК (реальный голос, GPU, новый сетап и его эффект), затем только явное разрешение на релиз.

**Распределение ответственности:** разработчик выполняет воспроизведение, проверку и доказательную квалификацию до передачи сборки. Владелец — финальная приёмка готового продукта, а не повторный поиск фундаментальных ошибок. При восстановлении контекста читать этот раздел первым. Не выпускать 0.9.5 и не сливать PR #183, пока допуск не доказан и владелец не одобрил релиз.

**Воспроизведение Candidate 46:** [поведенческий стенд, исходный FAIL, исправления архива, LIVE-планировщика и восстановления измерений](ARE_095_BEHAVIORAL_REPLAY.md). Допуск остаётся закрытым; это не очередной Candidate.

## Целевое видение 0.9.5 — утверждено владельцем 29.12.2026

**Release gate: NOT READY.** Этот раздел определяет обязательный результат 0.9.5 и имеет приоритет над историческими описаниями реализованных блоков ниже. Наличие модели, словаря параметров, успешного CI или нескольких голосовых сообщений не означает готовность интеллекта инженера.

### Блок A — техническая подготовка (29.12.2026)

Ревизия завершена: [технический контракт](ARE_095_BLOCK_A_TECHNICAL_CONTRACT.md) и [матрица 20/20 параметров](ARE_095_SETUP_MATRIX.json) — обязательные источники для следующего блока B и квалификации. Зафиксировано фактическое покрытие 1 направленный кандидат / 14 inspect-only / 5 catalog-only; аудит двух реальных FP1 выявил 49 из 63 уже декодированных dynamic channels вне RUN_CHANNELS. Контракт и матрица — требования, не готовая реализация. **B READY TO DEVELOP / RELEASE NOT READY.**

### Что должен получить пилот

Инженер — инициативный помощник **непосредственно во время FP1/FP2/FP3 и спринт-практики**, а не читатель шаблонов, архивный отчёт или ручной A/B-инструмент. Непрерывный цикл: LIVE UDP → качественные измерения по кругам и участкам → инженерная диагностика с ИИ → конкретная понятная голосовая рекомендация → изменение пилотом в игре в разрешённом окне → автоматическое подтверждение изменившегося сетапа → следующая серия → оценка эффекта и решение (оставить, уточнить, отменить). Пилот не обязан открывать SETUP LAB, историю, архив или вручную выбирать A/B. Текст сохраняется в хронологическом журнале, голос через существующий Voice Engine Руслан; имя инженера берётся из профиля. Инженер не записывает настройки в игру.

### Локальный AI Engine — действительный аналитик

- Qwen3 4B через существующий управляемый Ollama получает компактный структурированный контекст: реальные измерения, идентифицированные фазы/участки, динамику по кругам, сетап и его изменения, качество данных, условия, конкурирующие гипотезы, историю и цель практики. Модель должна анализировать взаимосвязи и выбирать обоснованную гипотезу, проверку и допустимое направление/параметр, а не только индекс готовой реплики. Выход структурирован, привязан к доказательствам; детерминированный валидатор проверяет числовые факты, причинность/уверенность, идентичность источника, допустимые параметры, пределы, шаг и разрешение. Никаких придуманных измерений или чисел.
- Разделить немедленное фактологическое/оперативное радио, асинхронный анализ техники и более глубокий анализ сетапа. Приоритетные сообщения работают без ИИ; модель не блокирует UDP, UI, запись, голос и Replay Studio. Нельзя считать тайм-аут нормальным основным сценарием работы аналитики. Вместо произвольного короткого дедлайна — измерить задержку загрузки, обработки контекста и генерации на целевом Windows ПК (i5-12400 / RTX 4060 8 GB / 32 GB), определить бюджеты по классу задач и ограниченный защитный тайм-аут от зависания; использовать контролируемую отмену, актуальность результата, объединение повторных запросов и ограниченную очередь. Результат глубокого анализа может поступить позднее, пока его доказательства, сетап, сессия, поколение/Flashback и условия ещё актуальны. Не ждать бесконечно, не блокировать эфир и не заменять полученный факт устаревшим советом.
- Отдельно наблюдать доступность модели, фактический запуск запроса, принятые/отклонённые результаты, тайм-ауты/отмены, задержку и причины; по возможности измерять прогрев, prompt evaluation и generation. При недоступном ИИ детерминированный режим честно обозначен. Статус «готов» и CPU smoke не являются доказательством принятого ответа на реальной практике.

### Полноценное SETUP Intelligence — 20/20 параметров, шесть разделов

| Раздел | Покрытие | Типы измеряемых признаков и проверок (не готовые универсальные рецепты) |
|---|---:|---|
| Аэродинамика | 2: переднее/заднее антикрыло | Баланс быстрых и медленных поворотов, устойчивость осей, скорость на прямых при сопоставимых DRS/ERS/топливе и условиях |
| Трансмиссия | 2: дифференциал под/без газа | Тяга, поведение ведущих колёс на разгоне, стабильность при сбросе газа и входе |
| Геометрия подвески | 4: развал и схождение передней/задней оси | Реакция на руление, боковое сцепление, температура/износ, сопротивление; учитывать доступность измерений и неоднозначность |
| Подвеска | 6: жёсткость передней/задней подвески, два стабилизатора, два клиренса | Реакция на неровности/поребрики, перемещения и нагрузки, стабильность осей, механический баланс и аэродинамическая платформа |
| Тормоза | 2: давление и передний баланс | Поведение при торможении, повторные нажатия, признаки блокировки и ось, тормозной путь и устойчивость |
| Шины | 4: давление каждого колеса | Температура (измеренные каналы), давление, износ, нагрузки и состав; различать отдельную шину и ось |

Для **каждого** из 20 параметров нужен инженерный контракт: признаки/источники, альтернативные причины и исключения, когда возможно направление изменения, сопутствующие компромиссы, проверяемая гипотеза, допустимые значения/единицы/шаг для текущей версии игры и меню, метод проверки эффекта, положительные и отрицательные тесты. Нельзя выдавать направление или точное значение без достаточных подтверждений; допустимый результат — конкретная проверка/дополнительное наблюдение с объяснением, каких данных не хватает. Не утверждать, что UDP всегда позволяет однозначно установить механическую причину. Не вынуждать инженера предлагать все настройки или непрерывно изменять сетап в каждом заезде. При подтверждённом случае параметр действительно может дойти до проверенной направленной рекомендации, а не оставаться только `inspect`. Числовые изменения небольшими проверенными шагами в допустимом меню, с учётом parc fermé; многопараметрический тест оценивается как конфигурация, не как доказательство эффекта каждого элемента. Не выдумывать абсолютные коэффициенты/физические единицы wire-каналов.

### Локализация и полезность радио

- Привязка к трассе и версии физики: проверенная нумерация поворотов/связок и сектор, дистанция от линии старта, вход/апекс/выход, торможение и разгон. Дистанция — только в технических доказательствах; в радио сектор, номер поворота/связки, знакомый ориентир или честное отсутствие точного номера. Не придумывать Tn. Анализировать контекст соседних фаз, отличать нормальный сброс газа для следующего поворота от возможной потери тяги; не диагностировать по единственному сигналу.
- Сообщение даёт пилоту **где / что измерено / что проверить или изменить / зачем / как оценим эффект**; короткий голос с русскими числительными, текст без технических идентификаторов, подробные доказательства в записи и диагностике, проверка возможности доставки. Общие фразы «на одном участке», «продолжай» без полезного контекста и одинаковые советы каждые два круга — дефект. Дедупликация по смыслу, участку, контексту и состоянию гипотезы; повтор допускается при существенном новом измерении, изменении условий/сетапа или подтверждённом результате проверки. Пилот получает новые полезные наблюдения по мере появления, без квоты искусственных реплик на круг.
- Локальный трафик: разделять наличие близкой машины и вероятное влияние именно на анализируемый участок с учётом относительного положения, направления движения, скорости, статуса и качества данных. Присутствие машины в радиусе 250 м (в том числе позади) само по себе не доказывает помеху. Трафик в другом повороте не должен автоматически блокировать локальную фактическую обратную связь. Для строгого A/B сохраняются более жёсткие требования сопоставимости; качество не подгоняется под желаемый результат.
- Память инженера: помнить гипотезу, предложенную проверку, что реально изменил пилот, результаты и нерешённые вопросы в пределах актуальной серии/сессии/подтверждённого уик-энда; не повторять совет как новый. Учитывать шины, топливо, погоду, повреждения, ассисты, машину/ревизию и условия. Не считать смену временных CarSetup значений подтверждённой редакцией; потеря свежести не стирает историю. Не требовать межсессионной ревизии для фактов текущей сессии; неизвестная ревизия ограничивает вывод о причинности при межсессионном сравнении. Flashback отзывает только отвергнутую часть истории/советы. ML LAB и долговременное обучение остаются независимыми от 0.9.5.

### Уточнение после живого QA на 13 кругах

[Корректировки после FP1](ARE_095_AFTER_QA.md): условная встроенная справочная сетка для известного build 25.1.27, формулы 13 и UDP 2026; никакого обязательного ручного ввода диапазонов. Подтверждённое меню имеет приоритет. Справочник не доказывает разрешение редактирования или физическую эффективность. На возврате в гараж инженер выдаёт числовой проверочный совет при наличии доказательств, иначе конкретный измеренный разбор и план следующего выезда. Краткое исчезновение телеметрии в одной подтверждённой временной линии не стирает завершённые круги. Все прежние release gates остаются обязательными.

### Автоматическая оценка результата

Без ручного выбора истории: надёжно фиксировать фактический сетап и независимые измерения, сравнивать репрезентативные серии и локальные участки до/после; учитывать трафик, условия, качество, темп, износ, расход и компромиссы. При достаточных данных сообщить улучшение/ухудшение/отсутствие различимого эффекта; иначе конкретно назвать недостающие данные. Предквалификационный брифинг формируется автоматически; ручной архивный A/B сохраняется как дополнительный инструмент. Не объявлять «лучший сетап» по одному быстрому кругу.

### Регрессия, выявленная на реальной FP1 29.12.2026

- 307 627 исходных пакетов; повторная обработка воспроизвела 5 аналитических реплик, в том числе три одинаковых на кругах 6, 8, 10. Отображаемая связь была готова, но 5 запросов к Qwen3, 0 принятых ответов, 5 тайм-аутов (последний 15 125 мс). Текущий механизм — 15 s HTTP / 20 s acceptance, а не полноценный анализ сетапа; тест Replay имитировал ИИ/голос, не измерял физическую доставку или GPU.
- В повторяющемся наблюдении на 2 700 м второго сектора круги 4–9 содержат сброс 100% → 0%, падение скорости 8–17 км/ч и смену направления руления между соседними измеренными участками. Точное место есть в данных, но отсутствует в радио; причина не установлена, возможен нормальный переход к следующему повороту. Регрессия обязана различать фазу, локализацию, неопределённость и повтор. Не считать доказанной ошибку пилота.
- Словарь охватывает 20/20, но направленная рекомендация в проверенном коде ограничена одним сценарием: снижение дифференциала под газом при подтверждённых взаимосвязанных сигналах. Остальные параметры — проверка/описание, а не полноценный путь рекомендации. **1/20 не равно 20/20**. Никакие пользовательские RAW/SQLite, имена профилей или личные записи не публикуются.

### Обязательная приёмка — все пункты до релиза

- [ ] Матрица 20/20: для каждого параметра тесты пригодных доказательств и конкурирующих причин/отказов; проверка направления, единиц, границ, шагов, контекста и разрешений, включая отсутствие ложных рекомендаций. Все шесть разделов проверены на воспроизводимых измеренных/явно синтетических сценариях, не только справочных текстах.
- [ ] Реальный закреплённый AI Engine на целевом ПК: принятые содержательные валидные результаты по репрезентативным задачам, замеры задержек и причины отказов. Не выдавать simulated/CPU smoke за NVIDIA QA; повтор предыдущего 0 из 5 означает FAIL. Надёжный неблокирующий fallback и отзыв устаревших решений при смене контекста/Flashback.
- [ ] Регрессия на указанной FP1 локально (без публикации исходника), другие практики/конфигурации и синтетический UDP: локализация, фазовая классификация и влияние трафика, полезные рекомендации без попугая; отсутствие ложных изменений сетапа; корректный счётчик кругов, Replay Studio и история.
- [ ] Реальный сквозной PS5 Pro → UDP 20777 → Windows: инженер регулярно сообщает полезную измеренную обратную связь при наличии данных, выдаёт обоснованную конкретную рекомендацию, пилот меняет сетап в игре, ARE подтверждает новый набор и сравнивает результат до окончания практики. Реальное озвучивание Русланом, текст, актуальность, отсутствие повторов и блокировок; при недостаточных данных честная конкретная проверка вместо выдуманного совета.
- [ ] Все обязательные прежние проверки, CI, frozen Windows Candidate, сохранность записей и профилей, Flashback, parc fermé, производительность, документы, signed upgrade/rollback; консолидированная приёмка владельцем. Не сливать Draft PR #183 и не выпускать 0.9.5 до явного разрешения владельца.

Следующие этапы остаются прежними: 0.9.6 RACE ANALYTICS → 0.9.7 Architecture & Performance → 1.0 RC без новых функций → 1.0. Стабильная 0.9.4, Launcher 2.0.1 и Ruslan Voice Engine 1.0.0 не меняются этим документом.

## Исправления после разбора ошибок требований и QA (29.12.2026)

См. [ARE_095_REQUIREMENTS_REVIEW.md](ARE_095_REQUIREMENTS_REVIEW.md): устранены неверная атрибуция перехода между поворотами, потеря локализации/доказательств в радио, повтор одинакового rolling-window наблюдения, потеря не поставленного во время прогрева запроса. Бюджет 60 s HTTP / 75 s acceptance временный и неблокирующий, не подтверждённая производительность RTX 4060; опционально выводятся реальные runtime timing fields. Полный локальный прогон 1149, 1080 pass, 69 skipped; private FP1 повторён с timeout probe, 5 аналитических реплик без трёх ложных дублей, физический GPU/голос не проверены. Следующие исторические записи 15/20 относятся к предыдущей реализации. Матрица 20/20 и целевой интеллект всё ещё release blocker.

## Revised release direction — LIVE first (owner approved)

> Historical implementation record; new mandatory scope and release gate are defined above.

A/B — LIVE evidence and proactive radio. The existing recorder fans
accepted packets into a bounded, non-blocking analysis worker. The same
diagnostic kernel consumes explicitly separate LIVE_RAW observations; these
must never authorize an archive experiment or a numeric garage step.
Completed laps are analyzed as soon as they arrive, without buttons or
archive registration. Regional evidence tolerates traffic elsewhere on the
lap. Corroborated traction loss hypotheses may trigger a directional
garage trial; single signals remain observations. A fresh owner, stage,
setup, generation and quiet delivery window are required for radio.

Weekend Intelligence uses FP1 balance/setup, FP2 race pace and tyres,
FP3 qualifying preparation, and combined Sprint/short practice as default
priorities. See [F1 weekend guide](https://www.formula1.com/en/latest/article/the-beginners-guide-to-the-f1-weekend.5RFZzGXNhEi9AEuMXwo987)
and [Mercedes practice overview](https://www.mercedesamgf1.com/news/what-is-the-format-of-a-race-weekend).
A measured low/high remaining-fuel estimate from repeated comparable
laps adjusts the focus independently of the official stage; this estimate
does not prove the driver's intent. Race focus also checks repeated
front/rear wear-rate imbalance. No fabricated qualifying/race simulation
or prescribed fuel load. Confirmed weekend identity allows bounded
in-memory notes from earlier practice stages; a recurrence must be
independently measured again before mentioning it. This cache is not
persisted after application restart and cannot establish equal car
revision or transferable setup effectiveness. A new profile/weekend
invalidates it; rewind invalidates notes from the affected session.

C — implemented: automatic same-session setup follow-up. A recent
three-lap baseline is retained when actual Car Setups values change; consecutive
edits before the next measured stint form one candidate configuration.
After three complete comparable new laps, compare paired lap times with
the existing noise gate and measured tyre/fuel use. Multiple changed
parameters are evaluated as a configuration, not as individually causal.
Whole-lap pace requires confirmed clear traffic and close observed fuel,
compound/age/wear, weather, track/air temperature, assists and car context.
For the single recommended on-throttle differential decrease, separately
check throttle-lift recurrence at the same measured exit points. Local
traffic clearance, similar entry speed, controls and observed adjacent
samples are mandatory; missing data is not improvement. This regional
comparison permits normal bounded fuel/tyre differences and cannot certify
whole-lap pace or wheel slip. It does not authorize a numeric setup step.
One result is sent through the existing guarded radio; SETUP LAB also
shows progress and evidence status. An unmatched series can be retried
only on a new non-overlapping series, for at most eight completed variant
laps or 15 minutes. Native Flashback retains completed lap evidence and
processed-lap counters strictly before the verified target, rolls back
abandoned setup marks, and discards the interrupted lap and queued advice.
A surviving original A/B baseline and actual setup edit may resume a
pending comparison without reusing an abandoned result. No stitching
across a partial lap; matching still requires consecutive measured
laps. The bounded detailed evidence window is eight laps; the separate
compact timeline retains processed counts beyond that window. Unknown
targets and a real session/owner change clear unverified continuity.
Telemetry discontinuity and hidden auxiliary changes invalidate pending
recommendations. Archive A/B remains optional and still requires explicit
conditions confirmation.

D — implemented: independently versioned, managed AI Engine 1.0.0.
The normal Windows x64 ARE startup automatically provisions the portable
Ollama 0.40.25 runtime and exact Qwen3 4B Instruct 2507 Q4_K_M model.
Runtime archive SHA-256, official model manifest SHA-256 and every OCI
blob digest are pinned to reviewed upstream sources. The archive is
retained as the integrity anchor for all extracted DLLs/executables;
the app verifies the existing tree and model before starting them.
Resumable HTTPS transfers, bounded safe extraction, app-owned staging,
atomic installation and cache locking protect interrupted installs.
AI Engine files are cached in the ARE user-data root (separate Candidate
QA root), not in the signed app or Launcher binary. New ARE releases can
pin a new AI Engine/runtime/model version independently; unchanged
verified files are reused. Initial transfer approx. 4.2 GB; allow about
10 GB free for the retained archive, extracted runtime and model.

ARE starts a private owned Ollama process on a free loopback port, with
an isolated model/home directory and cloud disabled. It never starts a
global service, edits PATH, installs a system application, uses a global
Ollama instance or requires an API key. Automatic provisioning is
enabled only in normal production bootstrap, not offline/frozen probes.
The Windows job object stops the owned child process tree when disabled
or the app closes. The user's AI toggle persists; missing internet or
space, cancellation and invalid integrity never block deterministic
telemetry/recording/voice. Transient failures retry in the background.
No update comes from an unpinned upstream latest tag. No third-party
runtime archive is uploaded to the ARE repository.

The model evaluates structured measured lap evidence and verified observations,
then chooses a topic and a compatible next driving check via a bounded schema.
It prepares before the drive and never cancels model warmup on Flashback.
Urgent radio, factual progress and corroborated garage invitations bypass
inference. A separate model assessment has a 15-second HTTP timeout and a
20-second acceptance deadline. A validated supplementary observation can
be queued without changing the already-published factual primary.
No free-text model radio, setting writes or cloud inference.
Prior response quality, latency and NVIDIA GPU fit still require physical
QA at RTX 4060 8 GB, i5-12400 and 32 GB RAM. CPU-smoke qualification of
the actual external sources includes mandatory Windows Defender scan
before launching the pinned runtime; it is not a GPU benchmark.
The standard portable runtime targets Windows x64 (NVIDIA/CPU);
additional AMD-specific acceleration is not yet physically qualified.

Sources: [Ollama standalone Windows](https://docs.ollama.com/windows),
[Ollama v0.40.25 assets](https://github.com/ollama/ollama/releases/expanded_assets/v0.40.25),
[Qwen3 official tag](https://ollama.com/library/qwen3:4b-instruct).
The component is optional internally, but installation is automatic for
the user; they only download Launcher and launch ARE. Launcher 2.0.1
and Ruslan Voice Engine 1.0.0 are unchanged.

E — LIVE-first interface and consolidated Candidate acceptance.
SETUP LAB's current and weekend views show practice focus, processed
lap observations, active advice and automatic setup comparison, without
an archive or an analysis button. LIVE ANALYTICS displays current practice
progress separately from the chronological radio transcript. The archive
workflow is an explicitly expandable additional section in History;
live configuration comparison remains available above it. No new data
writes or inference on the UI thread. Synthetic packet-based regressions
exercise the automatic advice and effect workflow and radio dispatch
without mounted views; the Windows Candidate workflow covers the frozen
app, isolated profile root and pinned voice. Real Windows/PS5 + Ollama
acceptance remains outstanding. No release/publication without owner approval.
Field QA follow-up (28 December): setup numbering and Flashback preservation
passed, but practice radio delivery and inference acceptance failed (two
requests, zero accepted, observed response latency 2062 ms). Practice radio
now preserves guarded synthesized messages through brief unsafe driving
windows and distinguishes queueing, playback start and acknowledged playback.
Rejected or timed-out model choices do not by themselves mark the runtime as
unavailable. Ordinary in-traffic series get measured coaching observations
and descriptive previous-setup pace comparisons without asserting causation;
strict causal comparison and directional setup-test requirements remain.
Synthetic regression covers the 6+4-lap traffic scenario and delayed audio
playback. Physical inference/audio is not yet requalified; release blocked.

Previous evidence and archive implementation details below are retained
for the optional retrospective workflow. Launcher and Ruslan unchanged.

## A1 implementation

The existing clean Data Core now exposes exact observed Session context
and track length only on the relevant packet. RunEvidenceCollector streams
bounded batches on the existing authorized worker. It records an observed
lap transition, time, setup content identity, fuel/tyre context, 50 m distance
bins (one sample/bin, no interpolation), source sequences and explicit
exclusion codes. Owner mismatch, forged fact provenance, stale channels,
mixed setup, invalid lap, pit, safety car, damage, ambiguous traffic,
weather changes, missing context and incomplete coverage fail closed.
A chronology seam discards the in-progress lap; a final partial lap is not
invented. Same-UID context changes clear cached setup and evidence state.

Distance/TTL/traffic/coverage thresholds are provisional conservative
engineering defaults, not verified F1 physics. Adjacent gap absence does not
establish a clear track; even positive gaps cannot rule out lapped traffic.
Eligibility is only a prefilter for later matching, not proof of a fair A/B
test. The descriptive tempo summary does not judge setup effectiveness.
No recommendations, radio, new persistence, user-facing UI or live hook yet.

Local audit of the owner's existing 2026 race archive: the first 12,000 raw
packets contain Car Setups (#5), Motion Ex (#13), and the relevant Lap,
Car Telemetry, Status, Damage and Session packets. This confirms availability
in that bounded sample only, not completeness/eligibility of the whole race.
No raw recording or personal telemetry leaves the local workspace.
Practice-mode evidence/permissions and full real replay runs are still gates.


## A2 implementation and local replay calibration

Distance samples carry the actual observed distance and game time plus the
exact retained control, lateral/longitudinal G and optional Motion Ex source
sequences (channel-specific freshness). `setup_corner_phases` classifies
approach braking, turn entry, cornering, turn exit and exit acceleration.
A measured contiguous run of at least two turning 50 m bins requires both
steering and lateral load; split on missing/ambiguous measurements, time gaps
and steering-sign changes. No track corner numbering, inferred apex or
interpolation. Single-bin/small/ambiguous turns remain unclassified.
Unknown wire slip is retained as evidence only, not interpreted as a
percentage or cause. Race observations can calibrate descriptive phase
detection but keep their exclusions. Only three or more distinct consecutive
prefilter-passed laps, same configuration/session/context and tight provisional
fuel/age/wear differences, may produce recurring exact-phase/bin evidence.
Not A/B efficacy, not permission to recommend a change.

The worker selects only relevant facts using an optional Data Core projection;
all retained references, ownership, source checks and chronology seams are
preserved. Other consumers keep the original full fact extraction. Local
developer-only command: `python ci/replay_setup_095.py path/to/race.sqlite`.
Explicit local file, read-only, source fingerprint checked, reports aggregate
counts only. Production must still use its existing profile authorization.

Full replay on the existing owner-provided 2026 race, local development host:
- 1,216,952 retained packet references; 15 Flashback events processed, no
  unresolved rewind or restart; 44,900 discarded rewind references and
  67,250 discarded previous-epoch references.
- 28 completed lap observations, 2,701 measured distance bins, median coverage
  100%; all 2,701 bins have sufficient measured input for phase classification.
- 257 observed phase windows, 1,104 classified bins (130 approach braking,
  216 entry, 409 cornering, 135 turn exit, 214 exit acceleration). The other
  bins are not assigned a corner phase, including straights and ambiguity.
- Zero laps pass the strict practice A/B prefilter (race context and
  ambiguous/close traffic); no recommendation/efficacy claim.
- Original source stat unchanged. First end-to-end A1 pass 276.29 s;
  projected A2 pass 162.92 s (53.84 s index + 109.08 s analysis on the same
  archive; concurrent workload differed, so these are measured observations
  not a controlled performance benchmark). No target PC benchmark yet.
- 26 focused/local regression tests pass; A2 full active CI checks passed.
  Actual Phase/window accuracy, thresholds and real practice matching still
  need review on representative footage/FP data. No new full-length race
  requested. Next: B, cautious diagnosis and engineering rules.


## B — engineering diagnosis and knowledge (development)

The qualitative catalogue in `setup_knowledge.py` covers exactly the 20
Foundation controls (not engine braking, ballast or separate fuel).
EA's [F1 25 setup guide](https://help.ea.com/en/articles/f1/f1-25/car-setups-guide/)
supports the broad categories and tradeoffs; individual parameter-direction
hypotheses are engineering defaults, **not** validated 2026 game slider
limits or guaranteed effects. No numeric adjustment/garage permission
is issued in B.

`setup_diagnostics.py` separates descriptive observations (including excluded
race laps, for local calibration) from hypotheses. Evidence records exact
source sequences, measured values and distance, lap and exclusion reasons.
Repeated steering response / loaded steering reversal can raise hypotheses
of understeer / oversteer but also trajectory, driver inputs or changes of
direction; throttle lift on exit is not proof of traction loss; brake
reapplication does not prove lockup; vertical load change does not prove
kerb contact or bottoming. Temperature and wear differences are measured
by wheel (RL/RR/FL/FR) with freshness and valid ranges; axle asymmetry
does not prove overheating, incorrect pressure or excessive degradation.
No universal ideal thermal target. New wheel facts extend the same fact
boundary; no second decoder/receiver.

High-rate `setup_wheel_rotation.py` observes relative wheel-speed ratios
from actual Motion Ex, requiring normal -> sustained anomaly (at least
3 observations and 80 ms) -> normal on a continuous timeline. Fresh
control/lap-distance context (<=100 ms in final implementation), bounded
events per lap, resets on gaps, setup change, lap boundaries and Flashback.
Braking-relative wheel speed drop and rear-relative rotation excess under
throttle are candidates for lockup/spin, **not** proof or measured slip
percentage. Wire units remain unknown, so only ratios within the same
wheel-speed channels are used. Unresolved/invalid episodes are dropped.

A diagnosis requires the same owner/session/setup/context and at least
three distinct consecutive prefilter-passed, comparable dry laps; same
symptom and distance bin recurring on those laps. Race, caution, invalid,
traffic ambiguity, stale and partial laps cannot create setup hypotheses.
Adjacent supported bins of one symptom are one region, not multiple
messages; at most eight returned hypothesis regions, ordered by evidence
support, with one region per observed family before additional regions, not a fabricated severity. No exact setting, permission, speech
or game write. Different setups within one recording are evaluated in
separate stints; ownership mismatch fails closed. C/D will add matched
A/B outcomes and game-menu permission/step verification before an actionable
recommendation.

Local full replay B1 (before high-rate extension): 1,216,952 retained
references, all 15 Flashback resolved, 28 lap observations, 2,701 bins,
257 phase windows, 1,104 classified bins. Observed 1,158 surface-temperature
asymmetry bins, 1,313 wear-asymmetry bins, 14 vertical-load changes and one
exit throttle lift; counts overlap and are not incident or diagnosis counts.
No eligible practice comparison and therefore zero setup hypotheses.
Source unchanged; 113.39 s end-to-end on this development host, not benchmark
on target PC. This is a race record, not evidence of the accuracy of
the provisional thresholds or of a faulty setup. Actual practice FP
calibration, 2026 editing limits/steps and controlled A/B still required.


Final B full replay (high-rate detector with 100 ms freshness and baseline
before pedal application/recovery after release): same 28 lap observations,
2,701 bins, 257 phase windows and same aggregate coarse symptoms as B1;
zero wheel-rotation episodes passed the strict detector and zero setup
hypotheses. A separate bounded raw signal audit across five 12,000-packet
windows included 8,615 Motion Ex packets: all had finite non-negative
wheel values, 8,504 had four positive values, 111 were all zero. This
establishes signal availability only; it does **not** establish absence of
lockup or spin or detector recall. The high-rate rules pass positive/negative
synthetic fixtures and still need real FP examples/threshold validation.
Final full pass 130.75 s end-to-end on development host; source stat unchanged.
47 focused/local regression tests PASS, including original verified facts
tests; full B PR CI pending. This completes the B implementation, not final
user acceptance or actionable advice. Next C: controlled A/B experiments,
profile-owned result provenance and uncertainty.


## C — controlled A/B evaluation (development)

`setup_ab_experiment.py` evaluates explicitly selected baseline and variant
stints, not a search for the best laps. Equal series of 3–8 consecutive
complete valid practice laps; ordinal pairing; 1–2 exact changed controls;
same observed game/build/circuit/rules/team/assists and hidden setup
(engine braking and ballast). Cross-recording comparison requires confirmed
same car revision, same observed weekend links, non-overlapping laps within
the same session, and a separate driver confirmation. No online comparison.
The driver must attest equal car/R&D, physics, grip, relevant driving aids
and modes (including ERS/DRS), no tow or unobserved traffic, and representative
driving. UDP cannot prove these conditions. Mixed/missing context fails closed.

Extra metadata is captured on authorized clean Session/Participants/Setup,
Status and Damage packets, with exact source sequences and fresh measurements.
No filling across Flashback seams; missing metadata does not invalidate
existing B observations. Pair gates: dry matching weather/visual compound,
track/air temperature range <=2 C, start fuel difference <=1 kg, tyre age
difference <=1 lap, each wheel start wear difference <=2 percentage points.
These are provisional conservative thresholds, not calibrated game physics.
No guessing of omitted wheel values or garage state.

Reports include signed median paired lap-time difference B-A, all paired
deltas, MAD and a practical noise floor max(150 ms, 2*MAD of each stint
and of paired differences), at least 75% sign agreement. Consistency
comparison requires >=5 laps (MAD difference >100 ms); per-wheel mean
measured wear per lap (0.2 pp provisional relevance threshold), fuel
consumption only if measured monotonic boundary values. Missing metrics
remain unavailable. Tradeoffs are explicit; objective-specific descriptive
status, not a universal recommendation or causal proof. Balanced objective
does not manufacture a winner. No statistical confidence percentage.

Immutable profile-bound result includes recipe, selected lap ranges, exact
setup changes, method version and source packet sequences. Worker-facing
`recompute_owned` resolves explicit ranges from caller-authorized registered
recordings and rechecks authorization before/after source read and return.
It never selects fastest laps, opens arbitrary files or writes game values.
No new DB/sidecar or profile migration yet: durable recipe storage, backup/
import/export and UI integration remain open for D. Real controlled FP
validation remains open; the existing race archive is a negative replay
control, not training or A/B proof. 54 focused/local regression tests pass,
including actual packet metadata under channel projection, matched outcomes,
noise, tradeoffs, incompatibility, revoked authorization and missing metrics.
No new full-length race is needed for this development block.


## D1 — SETUP LAB archive intelligence workflow

The existing three tabs remain. History has explicit "Анализ инженера" for
the selected registered 2026 recording. On the existing single cancellable
feature executor, the authorized clean index and packet cursor feed the
evidence collector. No scan on the Tk/UDP thread or on opening the screen;
the read-only source is guarded and stat-checked before and after, and
cached analysis is suppressed on revocation, file change, selection or
profile change. Simulated live data is not merged into archive analysis.
Only one analyzed archive held in memory. Existing fast history reads
remain separate, so merely looking up setup configurations does not trigger
full telemetry analysis.

Consecutive stable clean laps are split chronologically into fixed bounded
blocks up to 8 laps; max 32 blocks shown. Excluded laps and sequence/session/
setup seams split blocks. Diagnosis is the first 3-lap window satisfying the
existing B conditions within each block, never selected by pace/symptom.
Display includes repeated evidence laps, distance zone, alternatives, and
qualitative test hypotheses/tradeoffs. No repeated symptom != optimal setup.
Insufficient data shows exclusions, not invented advice.

A/B in the same recording: explicitly select two blocks, number of first
consecutive laps (3–8, not automatically shortened), purpose, human car/R&D
revision label and explicit comparable-conditions attestation. Report exact
changed parameters, paired median delta, noise threshold, consistency,
per-wheel wear/fuel (only observed), objective and tradeoffs. No claim of
causation. Source guard rechecked at interaction and display; old output
clears when source/selection/inputs change. Cross-recording selection,
persistent profile-owned recipes/portability and menu permission/numeric
step confirmation + guarded existing radio dispatch remain D2/D3 work.
No modifications to voice engine, launcher or live UDP. D1 adds 4 passing
local targeted tests + 1 Tk test skipped on headless development host; the
54 existing focused A–C regression tests also pass. CI and actual Windows
UI gate still required.

C final negative-control replay (prior commit): 1,216,952 retained packets,
15 Flashbacks, 28 observations, 0 clean practice and 0 A/B-qualified laps,
0 hypotheses, source stat unchanged; 135.89 s on dev host. Full active C
CI passed (scope, Linux, Windows and G4 frozen QA). No positive FP A/B proof.



## D3a — confirmed garage proposals and guarded radio

D2 full CI identified a protected historical signed 0.8.4 baseline conflict
(profiles.py and profile_portability.py hashes). Restored those files byte for
byte from D1; expected hashes fea16a216202af8601bcd90695392d5b81439688966a32e0af39d373720e7063
and fc447a205b5711b1d3ab512f07ca6dfc0cb3d800ee02ee2308b49586d834cdfa.
No signature, version manifest, historical test or launcher changes.
ExperimentRepository creates the additive non-cascading registry extension
in the existing database transaction, active-profile save/delete, profile
existence and exact source ledger recheck on retrieval. Soft deletion uses
the original tombstone lifecycle; original UUID recipes are inaccessible
until restored. Versioned transfer adapter reuses original signed backup,
integrity and progress primitives; actual 0.9 onboarding now selects the
new transfer route. Legacy v1–v3 archives remain readable. No version 0.9.5
release was made from the failing development commit.

SETUP LAB History now offers directional hypotheses only for repeated
measured evidence. Choose one symptom/parameter; driver explicitly enters
the actual menu min/max/step and revision, confirms editability and comparable
conditions, requests a one-step test. Host obtains a fresh real receiver
snapshot; source owner, stamp, matched setup, current local practice,
stationary garage, temperature/assist/context, generation and one-step
bounds are rechecked. No qualifying/race setup command, speculative
slider values, game writes or advice from an inspection-only hypothesis.
The permission is one-shot (15 s), request is explicit, and view selection,
profile/source change, loss/rewind/motion and changed setup invalidate it.

The existing LiveScreens090 routes the accepted proposal through
EngineerConversation's owned chronological stream (SETUP_TRIAL, <= one
entry per 30 s), existing recording radio journal and LocalRadioVoice.
Source range and parameter are included in evidence. No new UDP receiver,
TTS process type, voice model or launcher version. Voice accepts this
code only with a revocable predicate; checks at queue acceptance, before
synthesis, before playback, and while active on LIVE refresh. Callback
uses the receiver snapshot and read-only native-record guard, not Tk.
Stale/withdrawn advice is discarded or active playback cancelled; a
historical text entry does not guarantee audio playback. Current numeric
directions remain engineering hypotheses, not assured improvements.

Local targeted regression: 49 tests run (48 passed, 1 Tk unavailable on
headless host) plus 35 existing profile/Weekend/setup tests passed.
New synthetic tests cover owned live garage host dispatch, menu refusal,
motion and UI revocation, radio generation/cooldown and stale queued/active
speech. No actual audio or controlled FP validation on target PC this turn.
Full CI pending. Cross-recording A/B selection UI and pre-qual briefing
remain open; cross-recording recipes already supported in domain/storage.

## D3b — two recorded practice sessions

A/B comparison keeps the primary recording A and an explicitly selected B
from the active profile catalogue. B is read by the same cancellable
single background worker; only two analyzed reports are held for A/B.
Switching B or revoking a source clears the displayed result and attestation.
For distinct recordings the driver additionally confirms chronology and
same weekend; the domain independently verifies weekend identifiers,
context and matched conditions. No fastest-lap sampling or auto-shortening.
The saved recipe is recomputed against both exact owned reports; modifying
either file or switching profiles revokes access. To reopen a two-source
recipe, analyze both source recordings again. No cached result or audio
recommendation follows from an A/B comparison alone.

Local: 50 focused tests run (49 passed, one Tk unavailable) and 35 existing
regression tests passed. Added synthetic cross-recording save/read/revoke
coverage and desktop UI assertions. Real FP pair and Windows UI still
require validation. E pre-qual briefing remains open.

## E — pre-qualifying briefing and isolated candidate

The Weekend tab offers an explicit read-only briefing in the last practice
before Q/SQ or in the first qualifying stage, using at most the two already
analyzed practice recordings. A live, local, non-spectator, non-simulated
weekend with confirmed identifiers and current Car Setups is required.
Historical practice must match profile, team, build/mode/formula, circuit,
season, weekend and an actual preceding practice slot. Current 20 values,
auxiliary setup and assists are matched, not inferred from numbers.
Show per-series medians with fuel and track temperature, repeated observed
symptoms and limitations; no fastest-lap optimization or predicted Q lap.
An explicitly selected saved A/B experiment is recomputed from verified
source ranges, then revision is re-attested. Report the measured pace,
tradeoffs and whether current setup corresponds to A or B; do not assume
permission, a universal winning setup or issue a new radio change command
during qualifying. Source/generation/profile/setup/weather changes revoke the
display; refresh explicitly. No raw data committed.

D3b full active CI: five PASS, four intentionally skipped. E local: 55
focused tests run (54 passed, one Tk skipped), 35 existing regressions pass.
The candidate workflow builds a separate unsigned 0.9.5 frozen Windows app
from reviewed inventory, reuses pinned published Ruslan 1.0.0 and verifies the
native version, offline host/briefing, exact QA registry path, voice synthesis
and asset. No deployment or signing credentials. [Physical consolidated QA](ARE_095_QA.md)
remains required; candidate CI is not physical FP calibration or owner
approval. No Launcher changes.

## Candidate QA corrections

Race-only radio commands now require a fresh explicit race/sprint session fact at generation and speech revalidation. Unknown session context suppresses race tactics. Practice and qualifying still receive applicable condition warnings. The history-only button is renamed to distinguish it from engineer analysis. Physical regression remains required. Other owner-reported issues remain open until separately corrected and validated.

## Candidate QA: traffic-aware local evidence

Do not use leaderboard gap channels to screen practice laps. Exact player
and peer LapData slot distances use circular track coordinates with the
Participants count (fresh within 60 game seconds) as a completeness check.
This can flag outlap/lapped cars and wrap across the start line. Explicit
garage cars do not count as nearby traffic. Missing/inconsistent roster
or distance is unknown, not clear. A conservative 250 m radius is a
provisional proximity heuristic, not evidence of obstruction or aero wake.
Aggregate the worst observed context per 50 m bin. Keep all measured
telemetry, including near/unknown traffic. Regional recurrence can use
three consecutive otherwise comparable laps with only traffic exclusions,
but requires confirmed locally clear observations around each symptom.
Preserve original exclusions/provenance; regional results are not A/B
stints and cannot authorize a garage or radio setup command.
Whole-lap A/B remains strict, including unresolved coverage/traffic.
No changes to live race gap semantics or signed launcher/voice assets.

## Candidate QA: resource evidence independence

Per-lap resource state binds preceding fresh status/damage packet references
at both observed lap boundaries; no late backfill. Record separate distance
coverage and unknown duration for fuel, tyre identity, individual/maximum
wear and body damage. Brief interior holes are permitted only with actual
boundary data, >=90% channel coverage and <=1s unknown span (provisional
calibration thresholds). Detect observed refuel, changed compounds, age
regression, wear reset and damage even if a later packet overwrites the
state. Strict comparison/garage gates retain original exclusions and
complete four-wheel boundary data. Descriptive fuel and tyre deltas are
independent, only published for confirmed full laps with sufficient relevant
coverage, distinct boundary sources, and no contradictory resource changes.
Tyre asymmetry uses each measured axle and its own provenance, independent
of lateral-G. No synthetic resource values or automatic garage edits.

## Candidate QA: recommendation evidence
Repeated single-signal observations remain useful diagnostics, but do not
authorize numerical garage trials: throttle lift can be intentional and
steering correction can be normal driving. A directional on-throttle diff
trial now requires repeated Motion Ex rear-wheel relative rotation excess
plus separately measured subsequent throttle lift within two distance bins
on each of at least three comparable consecutive laps. Both locations must
have confirmed clear traffic; no claim of physical slip percentage. The
gate recomputes the paired evidence from the owned lap samples before
preparing a step, and checks integer percent bounds, existing menu and
freshness validations. Radio includes both observed signal codes, region and
lap source ranges and frames the step as an experiment. Other inspections
remain informative but do not activate garage or voice commands. No changes
to the Ruslan model or Launcher.


## Candidate QA remediation — 2026-12-28

- LIVE and archive setup history use the same CarSetup confirmation gate.
  A different configuration is provisional after repeated stationary garage
  observations; it becomes a new applied version only after repeated matching
  observations on a flying lap (fresh owned LapData and CarTelemetry, not the
  pit exit or out-lap). The first valid setup is an observed baseline, not
  proof of an edit. This rejects temporary alternate configurations in both
  garage and out-lap, even when they persist for many seconds. Confirmation is
  timestamped when corroborated, not backdated to a speculative garage edit.
  Rejected packets remain intact in the RAW recording and do not reset the
  LIVE series or form a new version. Ordinary timing, measured resources and
  driver-input observations remain available without fresh CarSetup; setup-
  specific feedback and strict A/B still require attributable evidence.
  Intra-session comparison identifies the current session; a car revision
  confirmation remains relevant to strict inter-session A/B, not value diff.
- In an ordinary stint, the first usable measured timed lap produces a
  factual report; subsequent progress checks occur on the second and then
  every second completed observation (and a newly verified diagnosis can
  take priority). Traffic/control-coverage exclusions cannot erase valid
  descriptive timing; unconfirmed laps or resource values remain unknown.
  Qwen's independent structured measured-lap analysis can add a distinct
  observation/check, never revoke the factual report or authorize a setting.
  Strict A/B and directional garage advice retain their original guards.
- Factual observations synthesize before a safe window and may wait up to
  90 seconds within their unchanged owner/setup/advice validity. Startup
  or synthesis errors get a bounded retry of the SAME message, then SAPI
  fallback if available. A play error is uncertain, not retryable or
  confirmed. Subsequent messages automatically attempt Ruslan recovery.
  Explicit error stage and sidecar error kind/exit are reported.
- SETUP LAB and LIVE ANALYTICS display recent comparison exclusion reasons and
  per-service actual local request/accepted response counters; raw telemetry
  and personal identifiers are not sent as a prompt.


## Candidate QA: recorded FP1 regression

The completed FP1 recording was valid and registered, but the global active
writer check hid it during FP2. Use the same path-specific proof in Replay
and Setup Lab: the completed-only sink writes under .pending; previously
sealed and registered sibling SQLite files remain readable. Unknown, legacy
active writers, unregistered and staged files are not authorized.

The 2026 LapData stream includes signed distances down to one track length
for outlaps and inlaps. Accept these within that bounded range and compare
cyclic distance; do not downgrade the entire field to unknown merely because
an outlap has not passed the timing line. The supplied FP1 improved from
zero to three of the last three strictly comparable laps. The first report
is independent of model latency; the redesigned supplemental model has a
15-second HTTP and 20-second acceptance deadline. The archived private
replay harness distinguishes queue submission, simulated safe-window
playback and confirmation; IPC tests use real child transport with a fake
speaker, and the Windows frozen candidate synthesizes a representative
analytical message using pinned Ruslan. These are not physical audio or
GPU QA. Raw telemetry is never added to GitHub.


## Блок B — состояние реализации (29.12.2026)

В ветке разработки реализованы расширенные измерения 2026 UDP, фазовые инженерные правила, региональный A/B по всем 20 параметрам, ранее испытанные целевые значения для всех 20 при воспроизводимом однофакторном эффекте, аттестация сеток меню в профиле и автоматический числовой контур до LIVE радио. Реализация B завершена, это **не физическая квалификация 20/20 и не релиз**. [Отчёт, ограничения и ворота](ARE_095_BLOCK_B_IMPLEMENTATION.md).

### Утверждённая последовательность разработки

1. A — целевая техническая ревизия.
2. B — SETUP Intelligence: инженерная диагностика, доказательные направления, точные значения только из подтверждённой сетки, оценка эффекта всех 20.
3. C — AI Intelligence: Qwen3 как аналитический компонент; исправление реального deep-ответа, исключение подмены фактического радио, полноценная аналитическая квалификация.
4. D — Race Engineer: понимание трассы, память инженера, инициативное радио, автоматическая оценка изменений.
5. E — комплексная приёмка после завершения A–D: записи, синтетический UDP, CI, производительность, затем единый живой QA на ПК владельца. Все физические ворота B включены в E. Не требовать промежуточных живых тестов, не объявлять release-ready до фактической приёмки.

Эта последовательность заменяет исторические этапы A–E выше; сохраняются целевые требования и запрет выдавать неподтверждённые диагнозы и числа.


### Блок C — AI Intelligence (29.12.2026, реализация)

Результаты предыдущих реальных прогонов Qwen3 показали противоречивые сочетания независимых полей решения. Протокол v2 передаёт измеренные признаки, гипотезы, альтернативные причины, фактические A/B сравнения и допустимые проверки; модель выбирает целостное аналитическое решение и ведущий источник доказательства. Независимый валидатор сохраняет запрет на неподтверждённые диагнозы, направления и числа; выбор модели связан с точным квалифицированным кандидатом B, включая отказ или проверку альтернативы. Фактическое радио не ждёт модель. Асинхронная очередь хранит последний актуальный запрос; защитный предел HTTP 120 с и начатой задачи 150 с (вместо прежних 60/75 с); очередь в этот бюджет не входит. Устаревшие по контексту и отменённые запросы, ошибки транспорта и отклонения ответа учитываются отдельно. Реальная модельная квалификация — 26 сценариев, включая все 20 настроек и отрицательные/конкурирующие гипотезы; [CI 52480977590](https://github.com/OldDubcev/AI-Race-Engineer/actions/runs/52480977590) — 26/26 PASS, 0 ошибок (20/20 настроек и 6/6 отрицательных/конкурирующих случаев), p50 26,398 с, p95 41,297 с на Windows CPU. Все 8 активных проверок коммита 6912027 прошли; 5 исторических workflows пропущены. Блок C завершён на уровне реализации и автоматической квалификации, следующий блок D. [Реализация, проверки и оставшиеся ворота](ARE_095_BLOCK_C_IMPLEMENTATION.md). Живой QA и измерения производительности остаются только в E после A–D.


### Блок D — Race Engineer (29.12.2026, реализация)

Измеренный участок и фаза, проверяемая задача пилоту, память подтверждённого уик-энда с сохранением переживших Flashback данных, инициативный вызов в боксы после квалифицированного решения и точное значение только в разрешённом гараже, автоматическая оценка новой серии и итоговый брифинг. Нумерация поворотов пока аттестована для указанной конфигурации Хунгароринга; иначе используется фактическая дистанция/сектор/фаза. Память оперативная. [Контракт и проверки D](ARE_095_BLOCK_D_IMPLEMENTATION.md). Комплексная приёмка E после автоматических проверок A–D; релиз не разрешён.


### Блок D+ — Track Intelligence (29.12.2026)

Расширяет D1 на 24 игровые конфигурации / 404 ориентира, включая Мадрид.
20 профилей основаны на записанных игровых интервалах; Barcelona, Monaco,
Montreal и Miami — реальные ориентиры, требующие повторного локального
подтверждения. Достоверность проверяется по UDP Session и фактическому сектору,
фазе, источникам измерений. LIVE, AI и архив используют общую привязку,
не угадывая номер при конфликте. [Контракт, источники, проверки и ограничения](ARE_095_TRACK_INTELLIGENCE.md).
Единая приёмка E остаётся обязательной; 24 отдельные ручные поездки не нужны.


### Блок E — комплексная приёмка (29.12.2026)

[Проверенная сборка, CPU-матрица Qwen 26/26, сквозная RAW-регрессия и остающиеся ворота](ARE_095_BLOCK_E_ACCEPTANCE.md). Не переносить результаты имитации на физический PS5/GPU/голос. Единственный [живой QA](ARE_095_QA.md); signed upgrade/rollback и явное разрешение владельца остаются release gate.
