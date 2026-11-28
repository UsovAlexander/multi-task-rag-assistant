# Реестр научных источников

Дата обращения: 28.11.2026. Глубина текущего изучения: аннотации, описания задач и доступные сведения первичных публикаций; систематическое чтение полных текстов и точных протоколов запланировано до 20.12.2026. Это стартовая подборка, не исчерпывающий систематический обзор. Год в таблице — год первоначальной работы; публикационная версия может быть позднее.

Обновление для L01: прочитаны полный текст v4 и приложения A–I, подготовлен [русский перевод и карточка](lewis-2020-rag.md). Для остальных работ сохраняется указанная выше глубина изучения.

| ID | Библиографическое описание и первоисточник | Для чего используется |
|---|---|---|
| L01 | Lewis et al. (2020). [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) | Основания RAG; исходная обучаемая модель отличается от нашего inference-only пайплайна |
| L02 | Gao et al. (2023/2024). [Retrieval-Augmented Generation for Large Language Models: A Survey](https://arxiv.org/abs/2312.10997) | Систематизация naive/advanced/modular RAG и точек улучшения |
| L03 | Robertson, Zaragoza (2009). [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019) | Теоретическая основа лексического baseline |
| L04 | Reimers, Gurevych (2019). [Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks](https://arxiv.org/abs/1908.10084) | Семантические векторные представления |
| L05 | Cormack, Clarke, Büttcher (2009). [Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods](https://doi.org/10.1145/1571941.1572114) | Объединение ранжирований; результат статьи не гарантия выигрыша на наших данных |
| L06 | Thakur et al. (2021). [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663) | Проверка переносимости retrieval по разным доменам |
| L07 | Nogueira, Cho (2019). [Passage Re-ranking with BERT](https://arxiv.org/abs/1901.04085) | Второй этап ранжирования пар query-document |
| L08 | Liu et al. (2023/2024). [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172) | Порядок и объем контекста; выводы для исследованных авторами моделей |
| L09 | Pourreza, Rafiei (2023). [DIN-SQL: Decomposed In-Context Learning of Text-to-SQL with Self-Correction](https://arxiv.org/abs/2304.11015) | Декомпозиция SQL workflow и коррекция |
| L10 | Lei et al. (2024/2025). [Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows](https://arxiv.org/abs/2411.07763) | Сложность корпоративного SQL и границы простых демонстрационных наборов |
| L11 | Es et al. (2023/2024). [RAGAS: Automated Evaluation of Retrieval Augmented Generation](https://arxiv.org/abs/2309.15217) | Дополнительная автоматическая оценка groundedness/relevance |

## Как расширять обзор

Для каждой работы после чтения: исследовательский вопрос → данные → метод → baseline → метрики → ограничения → применимость к ВКР; сохранить страницы/разделы, подтверждающие ключевые тезисы. Не сравнивать числа из разных датасетов как прямое соревнование.

Следующее пополнение: работы по multilingual embeddings и matching вакансий/резюме, неполной разметке и fairness, а также актуальные исследования 2025–2026 годов. В текущей подборке HR покрыт общими методами IR; специализированный обзор HR еще не завершен. Обновление поиска перед финальным текстом — апрель 2027.

Синтез: [обзор литературы](../literature-review.md). Организация знаний: [LLM Wiki](llm-wiki.md).
