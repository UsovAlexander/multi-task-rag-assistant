# Вики ВКР

Обновлено: 29.11.2026. Статус: проектирование, чекпойнт 1.

## Проект и исследования

- [Паспорт проекта](project.md) — цели, границы, результаты.
- [Архитектура v0.2](architecture.md) — компоненты, контракты и потоки.
- [План работы](roadmap.md) — сроки до 10.05.2027 и критерии приемки.
- [Обзор литературы](literature-review.md) — сравнение подходов и гипотезы.
- [Оценка качества](evaluation.md) — baseline, splits и метрики.
- [Открытые вопросы](open-questions.md) — неопределенности и сроки решений.
- [Этап подготовки корпоративных данных](retail-data.md) — изолированные RU/EN базы ювелирной сети, HTML-корпус, выбор периода и перенос на сервер.

## Сценарии

- [Text-to-SQL](scenarios/text-to-sql.md) — аналитик розничной компании.
- [Подбор кандидатов](scenarios/recruitment.md) — поиск и объяснение соответствия.
- [Расширения для розницы](scenarios/retail-opportunities.md) — кандидаты за пределами MVP.

## Источники и решения

- [Научные источники](sources/literature.md) — первичные публикации и глубина изучения.
- [Обзор RAG для LLM](sources/gao-2024-rag-survey.md) — полнотекстовое чтение Gao et al. v5 и русский перевод.
- [Теоретическая основа BM25](sources/robertson-2009-bm25.md) — полнотекстовое чтение Robertson и Zaragoza и русский перевод.
- [Исходная статья RAG](sources/lewis-2020-rag.md) — полнотекстовое чтение Lewis et al. и русский перевод.
- [Каталог русских переводов](../docs/translations/index.md) — 11 предоставленных научных работ, версии и охват.
- [Reimers и Gurevych — Sentence-BERT](sources/reimers-2019-sbert.md) — чтение 1908.10084v1 и русская версия.
- [Cormack, Clarke и Büttcher — RRF](sources/cormack-2009-rrf.md) — чтение 1571941.1572114 и русская версия.
- [Thakur et al. — BEIR](sources/thakur-2021-beir.md) — чтение 2104.08663v4 и русская версия.
- [Nogueira и Cho — BERT reranking](sources/nogueira-2019-reranking.md) — чтение 1901.04085v5 и русская версия.
- [Liu et al. — Lost in the Middle](sources/liu-2023-lost-middle.md) — чтение 2307.03172v3 и русская версия.
- [Pourreza и Rafiei — DIN-SQL](sources/pourreza-2023-din-sql.md) — чтение 2304.11015v3 и русская версия.
- [Lei et al. — Spider 2.0](sources/lei-2025-spider2.md) — чтение 2411.07763v2 и русская версия.
- [Es et al. — RAGAS](sources/es-2025-ragas.md) — чтение 2309.15217v2 и русская версия.
- [Служебный контекст разработки](sources/existing-projects.md) — внутренняя запись источников; не часть описания функциональности.
- [Метод LLM Wiki](sources/llm-wiki.md) — организация проектных знаний.
- [BlendSQL](sources/blendsql.md) — SQL с LLM-операторами для таблично-текстовых задач; кандидат на эксперимент.
- [ADR-001: общее ядро и два сценария](decisions/001-modular-core.md) — начальное решение.
- [ADR-002: веб-стек](decisions/002-web-stack.md) — FastAPI, отдельный frontend и предпочтение React.
- [Журнал](log.md) — история существенных изменений.

Первичное задание: [raw/project-brief-2026-11-28.md](../raw/project-brief-2026-11-28.md). Правила сопровождения: [AGENTS.md](../AGENTS.md). Вики хранит знания о разработке; runtime-корпуса SQL/HR будут версионироваться отдельно.
