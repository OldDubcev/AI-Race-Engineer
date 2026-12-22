> **Historical snapshot — reviewed 22.12.2026.** The dated design/QA evidence below is retained for traceability. It is not the current release status or installation procedure. [Current documentation index](README.md) · [Current release status](PROJECT_STATUS.md).

> **ДЕЙСТВУЮЩАЯ ПОЛИТИКА — 15.12.2026:** утверждён переход от монолитной 0.9.0 к компактной 0.9.0 и последующим 0.9.x. Актуальные правила, границы и реестр устаревших утверждений: **[DEVELOPMENT_AND_RELEASE_POLICY.md](DEVELOPMENT_AND_RELEASE_POLICY.md)**. Исторические планы/QA-блоки ниже сохраняются как свидетельства, но не определяют новый release scope. Не merge/release без parity и приёмки.

---

# ARE v0.9.0 — ревизия Pull Requests и новая политика интеграции

**Дата:** 13.12.2026 · **Аудит источника:** GitHub Search PR (25 open на момент начала) + `compare_commits` ancestor/head. **Production main и tag v0.8.4 не изменять.**

## 1. Почему 25 PR мешали управлению проектом

Вместо независимых PR, которые можно рассмотреть/слить по одному, создана цепочка последовательных **stacked draft PR**: следующий PR основывается на ветке предыдущего. Часть PR уже полностью включена в историю финальной dev-ветки, но все остаются открытыми и показывают собственные CI. При любой новой правке запускается несколько шумных workflow; `cancel-in-progress` оставляет серые `Cancelled`, а новые ошибки трудно связать с реальной готовностью.

Граф основных зависимостей (стрелка = следующий этап, а НЕ разрешение на merge):

```text
main
  ↳ #52 lap pace → #53 lap comparison → #56 integration foundation
    ↳ #57 AppShell → #58 Overview → #59 Replay worker → #61 profile guard
      ↳ #63 dashboard → #64 visual fidelity → #66 assets → #67 candidate (main)
        ↳ #71 owned Replay → #72 offline Replay → #73 lap selectors
          ↳ #75 registry → #76 UDP domain → #77 consumers → #78 LIVE host
            ↳ #79 simulated UDP → #81 latest car/HUD/peloton UI
```

**Особенность:** `#71` изменялся уже после появления release-candidate. По `compare_commits` ветка `integration/are-090-release-candidate` и latest feature **diverged: 152 ahead / 1 behind**. Нельзя считать, что PR #81 достаточно просто слить в #67 без аккуратной интеграции. Не force-push и не менять base неосмотрительно.

## 2. Состояние и решения

| Класс | PR | Решение | Основание |
|---|---|---|---|
| Product baseline / historical | [#32](https://github.com/OldDubcev/AI-Race-Engineer/pull/32) | оставить в отдельной 0.8.x группе до проверки | ветка `integration/are-v084-ci-validation`, конфликтует с main |
| Launcher metadata hotfix | [#38](https://github.com/OldDubcev/AI-Race-Engineer/pull/38) | оставить отдельным maintenance PR | `fix/windows-exe-version-metadata`, mergeable=false; не смешивать с 0.9 |
| Source architecture research | [#54](https://github.com/OldDubcev/AI-Race-Engineer/pull/54) | оставить для отдельной сверки | audit branch diverged, 6 unique commits; docs/benchmark содержится в 0.9 integration, но не удалять аудит без проверки |
| UI modularity draft | [#55](https://github.com/OldDubcev/AI-Race-Engineer/pull/55) | оставить для сверки | branch diverged, 7 unique commits |
| CI optimization | [#62](https://github.com/OldDubcev/AI-Race-Engineer/pull/62) | оставить отдельным проверяемым CI change | branch from main; обсуждать применимость к production без преждевременного merge |
| **Production 0.9 integration gate** | **[#67](https://github.com/OldDubcev/AI-Race-Engineer/pull/67)** | **ОТКРЫТ/ЗАБЛОКИРОВАН, не merge** | full parity #82 и release checks не готовы |
| **0.9 UI/LIVE component work** | **[#81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81)** | **ОТКРЫТ/ЧЕРНОВИК, не merge в main** | пользователь тестирует isolated Windows Preview, это не production |
| **Fully inherited historical stack** | **#52, #53, #56, #57, #58, #59, #61, #63, #64, #66, #71, #72, #73, #75, #76, #77, #78, #79** | архивировать как superseded без удаления веток | сравнение `head PR → feature/are-090-race-control-peloton-fidelity`: `ahead>0, behind=0` для всех перечисленных. Их полный commit ancestry уже содержится в #81. |

**Закрытие старого PR** не удаляет коммиты и ветку, не сливает её в main и не доказывает functional parity. Все исторические ссылки остаются доступны. Если конкретное изменение из старого PR не прошло реальную интеграцию, оно остаётся в master parity matrix и не считается принятым.

## 3. Нормы для новых PR

1. **Один активный epic PR на подсистему, а не 20 nested draft.** Параллельные PR возможны только если они действительно независимы и у них понятный base.
2. **PR template:** Purpose → Production baseline impact → Changed modules → Feature parity matrix IDs → Data migrations (default NONE) → Security/privacy → Tests+links → Windows visual QA → Rollback → Known gaps → Release status.
3. **У каждого PR один корректный base.** Избегаем неочевидной цепочки inheritance между десятками branch. Итоговый release PR `main` остаётся draft, пока все gates P01–P16 и G1–G5 не закрыты.
4. **CI только на актуальной ветке.** `cancel-in-progress` допустим для новых коммитов, но групповые изменения commit в разумных пакетах уменьшают шум.
5. **Источник истины о готовности** — architecture parity doc, проверенные PR/CI runs, настоящие Windows/PS5 smoke. Существование Preview EXE не заменяет тест всей программы.
6. **Никаких прямых изменений `main`, выпуска, auto-update или профилей** по ходу реструктуризации. Нельзя удалять старые ветки, пока новую integration branch не проверили и не согласовали.
7. **Очередь разработки:** #82 full functionality → #80 Race Control/Peloton UX → real package+Launcher → user signoff. Пользователь попросил не выдавать новый Preview, пока собирает недостатки; это ограничение сохраняется.

## 4. Экономия CI без потери качества

Два верхних технических PR (#67, #81) + отдельныеmaintenance PR (#32, #38, #54, #55, #62) имеют понятные роли; архивные stacking PR закрываются, чтобы не плодить дублирующие checks. Новая full e2e integration проверка должна требовать реальные команды в CI: production entrypoint, профили, Replay, отзыв, проверка ZIP/SQLite, Windows frozen launcher. **Нельзя помечать успешный тест isolated Preview как full production PASS**.

## 5. Канонические документы

- [Архитектурная ревизия и parity P01–P16](ARE_090_ARCHITECTURE_PARITY_REVIEW.md)
- [Функциональный release blocker #82](https://github.com/OldDubcev/AI-Race-Engineer/issues/82)
- [UI fidelity blocker #80](https://github.com/OldDubcev/AI-Race-Engineer/issues/80)
- [Full integration PR #67](https://github.com/OldDubcev/AI-Race-Engineer/pull/67)
- [Current isolated UI/LIVE PR #81](https://github.com/OldDubcev/AI-Race-Engineer/pull/81)
