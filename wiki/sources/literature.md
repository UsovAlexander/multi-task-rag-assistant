# Реестр научных источников

Обновлено: 29.11.2026. Предоставленные полные тексты L01–L11 изучены; точная редакция, охват перевода и ограничения указаны в карточках. Воспроизведение экспериментов и аудит кода не выполнены. Это стартовая подборка, не исчерпывающий систематический обзор. Год в таблице — год первоначальной работы; публикационная версия может быть позднее.

Обновление для L01: прочитаны полный текст v4 и приложения A–I, подготовлен [русский перевод и карточка](lewis-2020-rag.md). Обновление для L02 (29.11.2026): прочитаны основной текст I–VIII v5, четыре таблицы, подписи шести рисунков и библиография; подготовлены [русский перевод и карточка](gao-2024-rag-survey.md). Для L03 (29.11.2026) прочитаны главы 1–6, сноски, таблица, рисунки и библиография предоставленного PDF; подготовлен [русский перевод и карточка](robertson-2009-bm25.md). Для L04–L11 (29.11.2026) изучены предоставленные PDF и созданы отдельные карточки; [каталог русских версий](../../docs/translations/index.md). В DIN-SQL и Spider 2.0 повторяющиеся фрагменты переданы компактно, исходные английские промпты и код сохранены с русскими пояснениями. Это не построчный перевод всех промптов.

| ID | Библиографическое описание и первоисточник | Для чего используется |
|---|---|---|
| L01 | Lewis et al. (2020). [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) | Основания RAG; исходная обучаемая модель отличается от нашего inference-only пайплайна |
| L02 | Gao et al. (2023/2024). [Retrieval-Augmented Generation for Large Language Models: A Survey](https://arxiv.org/abs/2312.10997) | Систематизация naive/advanced/modular RAG и точек улучшения |
| L03 | Robertson, Zaragoza (2009). [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019); [полный PDF](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf), [карточка](robertson-2009-bm25.md) | Теоретическая основа лексического baseline |
| L04 | Reimers, Gurevych (2019). [Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks](https://arxiv.org/abs/1908.10084); [карточка и русская версия](reimers-2019-sbert.md) | Семантические векторные представления |
| L05 | Cormack, Clarke, Büttcher (2009). [Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods](https://doi.org/10.1145/1571941.1572114); [карточка и русская версия](cormack-2009-rrf.md) | Объединение ранжирований; результат статьи не гарантия выигрыша на наших данных |
| L06 | Thakur et al. (2021). [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663); [карточка и русская версия](thakur-2021-beir.md) | Проверка переносимости retrieval по разным доменам |
| L07 | Nogueira, Cho (2019). [Passage Re-ranking with BERT](https://arxiv.org/abs/1901.04085); [карточка и русская версия](nogueira-2019-reranking.md) | Второй этап ранжирования пар query-document |
| L08 | Liu et al. (2023/2024). [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172); [карточка и русская версия](liu-2023-lost-middle.md) | Порядок и объем контекста; выводы для исследованных авторами моделей |
| L09 | Pourreza, Rafiei (2023). [DIN-SQL: Decomposed In-Context Learning of Text-to-SQL with Self-Correction](https://arxiv.org/abs/2304.11015); [карточка и русская версия](pourreza-2023-din-sql.md) | Декомпозиция SQL workflow и коррекция |
| L10 | Lei et al. (2024/2025). [Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows](https://arxiv.org/abs/2411.07763); [карточка и русская версия](lei-2025-spider2.md) | Сложность корпоративного SQL и границы простых демонстрационных наборов |
| L11 | Es et al. (2023/2025). [RAGAS: Automated Evaluation of Retrieval Augmented Generation](https://arxiv.org/abs/2309.15217); [карточка и русская версия](es-2025-ragas.md) | Дополнительная автоматическая оценка groundedness/relevance |

## Как расширять обзор

Для каждой работы после чтения: исследовательский вопрос → данные → метод → baseline → метрики → ограничения → применимость к ВКР; сохранить страницы/разделы, подтверждающие ключевые тезисы. Не сравнивать числа из разных датасетов как прямое соревнование.

Следующее пополнение: работы по multilingual embeddings и matching вакансий/резюме, неполной разметке и fairness, а также актуальные исследования 2025–2026 годов. В текущей подборке HR покрыт общими методами IR; специализированный обзор HR еще не завершен. Обновление поиска перед финальным текстом — апрель 2027.

Синтез: [обзор литературы](../literature-review.md). Организация знаний: [LLM Wiki](llm-wiki.md).
