CREATE DATABASE IF NOT EXISTS `retail_data_ru`;

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Подразделений` (
  `Код_Подразделения` UInt32 COMMENT 'Уникальный ключ подразделения',
  `Код_Родителя` Nullable(UInt32) COMMENT 'Родитель в организационной структуре',
  `Наименование` String COMMENT 'Название подразделения',
  `Тип` LowCardinality(String) COMMENT 'Магазин, склад или офис',
  `Город` LowCardinality(String) COMMENT 'Город расположения',
  `Регион` LowCardinality(String) COMMENT 'Управленческий регион',
  `Формат` LowCardinality(String) COMMENT 'Торговый центр, улица, склад, офис',
  `Дата_Открытия` Date COMMENT 'Дата начала работы; до начала фактов'
)
ENGINE = MergeTree
ORDER BY (`Код_Подразделения`)
COMMENT 'Магазины, основной склад и офис компании. Одна строка на подразделение';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Сотрудников` (
  `Код_Сотрудника` UInt32 COMMENT 'Ключ сотрудника',
  `Код_Подразделения` UInt32 COMMENT 'Место работы',
  `ФИО` String COMMENT 'Вымышленное имя, английская версия — транслитерация',
  `Должность` LowCardinality(String) COMMENT 'Должность сотрудника',
  `Дата_Приема` Date COMMENT 'Дата приема до первой продажи',
  `Месячный_Оклад` Decimal(14,2) COMMENT 'Месячный оклад в RUB, не годовой'
)
ENGINE = MergeTree
ORDER BY (`Код_Сотрудника`)
COMMENT 'Синтетические сотрудники сети. Одна строка на сотрудника, текущее назначение';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Поставщиков` (
  `Код_Поставщика` UInt32 COMMENT 'Ключ поставщика',
  `Наименование` String COMMENT 'Название вымышленной компании',
  `Срок_Поставки_Дней` UInt16 COMMENT 'Нормативный срок поставки в днях'
)
ENGINE = MergeTree
ORDER BY (`Код_Поставщика`)
COMMENT 'Вымышленные производители украшений. Одна строка на поставщика';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Вставок` (
  `Код_Вставки` UInt32 COMMENT 'Ключ типа вставки',
  `Наименование` String COMMENT 'Название камня',
  `Происхождение` LowCardinality(String) COMMENT 'Природная или синтетическая вставка'
)
ENGINE = MergeTree
ORDER BY (`Код_Вставки`)
COMMENT 'Типы ювелирных вставок. Одна строка на тип вставки';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Товаров` (
  `Код_Товара` UInt32 COMMENT 'Ключ модели',
  `Артикул` String COMMENT 'Артикул; одинаков в RU и EN',
  `Наименование` String COMMENT 'Название украшения',
  `Категория` LowCardinality(String) COMMENT 'Кольца, серьги, цепи, браслеты, подвески, броши',
  `Металл` LowCardinality(String) COMMENT 'Материал изделия',
  `Проба` UInt16 COMMENT 'Проба металла в тысячных долях',
  `Коллекция` LowCardinality(String) COMMENT 'Коллекция дизайна',
  `Код_Поставщика` UInt32 COMMENT 'Производитель',
  `Код_Вставки` Nullable(UInt32) COMMENT 'Тип вставки; NULL без вставок',
  `Вес_Вставок_Карат` Decimal(8,3) COMMENT 'Суммарный вес вставок модели в каратах',
  `Описание` String COMMENT 'Текст карточки товара для RAG'
)
ENGINE = MergeTree
ORDER BY (`Код_Товара`)
COMMENT 'Модели ювелирных изделий. Одна строка на артикул модели без размера';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Варианты_Товаров` (
  `Код_SKU` UInt32 COMMENT 'Ключ размерного варианта',
  `Код_Товара` UInt32 COMMENT 'Модель изделия',
  `SKU` String COMMENT 'Уникальный код артикула и размера',
  `Размер` String COMMENT 'Размер кольца, длина в см или единый размер',
  `Вес_Грамм` Decimal(8,3) COMMENT 'Расчетный вес изделия в граммах',
  `Розничная_Цена` Decimal(14,2) COMMENT 'Базовая цена единицы в RUB с НДС',
  `Себестоимость` Decimal(14,2) COMMENT 'Учетная себестоимость единицы RUB'
)
ENGINE = MergeTree
ORDER BY (`Код_SKU`)
COMMENT 'Размерные варианты моделей. Одна строка на артикул и размер; SKU — единица учета';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Клиентов` (
  `Код_Клиента` UInt32 COMMENT 'Ключ клиента; без телефона и email',
  `Псевдоним` String COMMENT 'Вымышленный псевдоним клиента',
  `Уровень_Лояльности` LowCardinality(String) COMMENT 'Уровень лояльности',
  `Дата_Регистрации` Date COMMENT 'Дата регистрации до первой покупки'
)
ENGINE = MergeTree
ORDER BY (`Код_Клиента`)
COMMENT 'Синтетические обезличенные клиенты. Одна строка на клиента программы лояльности';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Справочник_Акций` (
  `Код_Акции` UInt32 COMMENT 'Ключ акции',
  `Наименование` String COMMENT 'Название акции',
  `Дата_Начала` Date COMMENT 'Первый день включительно',
  `Дата_Окончания` Date COMMENT 'Последний день включительно',
  `Скидка_Процент` UInt8 COMMENT 'Процент скидки, 0–100',
  `Условия` String COMMENT 'Область применения; акции не суммируются'
)
ENGINE = MergeTree
ORDER BY (`Код_Акции`)
COMMENT 'Акции компании и срок их действия. Одна строка на акцию';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Товары_Акций` (
  `Код_Акции` UInt32 COMMENT 'Акция',
  `Код_Товара` UInt32 COMMENT 'Участвующая модель'
)
ENGINE = MergeTree
ORDER BY (`Код_Акции`, `Код_Товара`)
COMMENT 'Ассортимент акций. Одна строка на акцию и модель';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Онлайн_Заказы` (
  `Код_Заказа` UInt64 COMMENT 'Ключ заказа',
  `Дата_Создания` DateTime('Europe/Moscow') COMMENT 'Время оформления заказа',
  `Код_Клиента` UInt32 COMMENT 'Клиент',
  `Код_Подразделения` UInt32 COMMENT 'Место отгрузки; склад или магазин',
  `Статус` LowCardinality(String) COMMENT 'Выполнен или отменен',
  `Способ_Получения` LowCardinality(String) COMMENT 'Самовывоз или доставка',
  `Сумма_Заказа` Decimal(14,2) COMMENT 'Сумма строк со скидкой, не самостоятельная выручка'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата_Создания`)
ORDER BY (`Дата_Создания`, `Код_Заказа`)
COMMENT 'Все онлайн-заказы, включая отмененные. Одна строка на заказ, итоговый статус';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Состав_Онлайн_Заказов` (
  `Код_Строки_Заказа` UInt64 COMMENT 'Уникальный ключ строки',
  `Код_Заказа` UInt64 COMMENT 'Родительский заказ',
  `Код_SKU` UInt32 COMMENT 'Размерный вариант',
  `Количество` UInt16 COMMENT 'Заказанное количество',
  `Сумма_Строки` Decimal(14,2) COMMENT 'Сумма после скидки RUB'
)
ENGINE = MergeTree
ORDER BY (`Код_Заказа`, `Код_Строки_Заказа`)
COMMENT 'Товарные строки заказов. Одна строка на позицию заказа';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Чеки` (
  `Код_Чека` UInt64 COMMENT 'Ключ чека',
  `Дата_Время` DateTime('Europe/Moscow') COMMENT 'Время продажи',
  `Код_Подразделения` UInt32 COMMENT 'Место продажи/отгрузки',
  `Код_Сотрудника` UInt32 COMMENT 'Ответственный сотрудник подразделения',
  `Код_Клиента` UInt32 COMMENT 'Клиент',
  `Канал` LowCardinality(String) COMMENT 'Магазин или онлайн',
  `Код_Заказа` Nullable(UInt64) COMMENT 'Онлайн-заказ; NULL для офлайна'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата_Время`)
ORDER BY (`Дата_Время`, `Код_Чека`)
COMMENT 'Выполненные покупки всех каналов. Одна строка на чек, не на изделие';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Продажи` (
  `Код_Продажи` UInt64 COMMENT 'Уникальный ключ строки продажи',
  `Код_Чека` UInt64 COMMENT 'Родительский чек',
  `Дата_Продажи` Date COMMENT 'Бизнес-дата продажи',
  `Код_Подразделения` UInt32 COMMENT 'Подразделение продажи, включая склад для доставки',
  `Код_Сотрудника` UInt32 COMMENT 'Ответственный сотрудник',
  `Код_SKU` UInt32 COMMENT 'Товар и размер через SKU',
  `Код_Акции` Nullable(UInt32) COMMENT 'Примененная акция; не суммируется с другой',
  `Количество` UInt16 COMMENT 'Положительное проданное количество',
  `Цена_До_Скидки` Decimal(14,2) COMMENT 'Цена единицы до скидки',
  `Сумма_Скидки` Decimal(14,2) COMMENT 'Скидка всей строки RUB',
  `Выручка` Decimal(14,2) COMMENT 'quantity × unit_price − discount_amount, RUB с НДС',
  `Себестоимость_Строки` Decimal(14,2) COMMENT 'Себестоимость всей строки RUB'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата_Продажи`)
ORDER BY (`Дата_Продажи`, `Код_Подразделения`, `Код_Продажи`)
COMMENT 'Проданные изделия всех каналов. Одна строка чека по SKU; возвраты отдельно';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Возвраты` (
  `Код_Возврата` UInt64 COMMENT 'Ключ возврата',
  `Код_Продажи` UInt64 COMMENT 'Исходная строка продажи',
  `Дата_Возврата` Date COMMENT 'Дата не раньше продажи',
  `Код_Подразделения` UInt32 COMMENT 'Подразделение возврата',
  `Код_SKU` UInt32 COMMENT 'Возвращенный вариант',
  `Количество` UInt16 COMMENT 'Количество, положительное',
  `Сумма_Возврата` Decimal(14,2) COMMENT 'Возвращенная сумма после исходной скидки',
  `Себестоимость_Возврата` Decimal(14,2) COMMENT 'Возвращенная себестоимость',
  `Причина` LowCardinality(String) COMMENT 'Синтетическая причина; не юридический регламент'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата_Возврата`)
ORDER BY (`Дата_Возврата`, `Код_Возврата`)
COMMENT 'Синтетические возвраты проданных изделий. Одна строка на возврат строки продажи; не более одного';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Движения_Товаров` (
  `Код_Движения` UInt64 COMMENT 'Ключ движения',
  `Дата` Date COMMENT 'Бизнес-дата движения',
  `Код_Подразделения` UInt32 COMMENT 'Место хранения',
  `Код_SKU` UInt32 COMMENT 'Размерный вариант',
  `Вид_Движения` LowCardinality(String) COMMENT 'Начальное наличие, поставка, перемещение, продажа, возврат',
  `Изменение_Количества` Int32 COMMENT 'Подписанное изменение; расход отрицательный',
  `Код_Основания` UInt64 COMMENT 'sale_id/return_id/transfer_id; 0 для начального наличия'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата`)
ORDER BY (`Дата`, `Код_Подразделения`, `Код_SKU`, `Код_Движения`)
COMMENT 'Все изменения физического наличия. Одна строка на изменение SKU в подразделении';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Остатки` (
  `Дата` Date COMMENT 'Снимок на конец дня, не суммировать по датам',
  `Код_Подразделения` UInt32 COMMENT 'Магазин или основной склад, не офис',
  `Код_SKU` UInt32 COMMENT 'Артикул и размер через Варианты_Товаров',
  `В_Наличии` Int32 COMMENT 'Физическое наличие, всегда >= 0',
  `В_Резерве` UInt16 COMMENT 'В модели все заказы завершены к концу дня, поэтому 0',
  `Доступно` Int32 COMMENT 'on_hand − reserved'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата`)
ORDER BY (`Дата`, `Код_Подразделения`, `Код_SKU`)
COMMENT 'История наличия по каждому дню. Дата × подразделение хранения × SKU; включает нулевые остатки';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Планы_Продаж` (
  `Месяц` Date COMMENT 'Первый день месяца',
  `Код_Подразделения` UInt32 COMMENT 'Подразделение',
  `План_Выручки` Decimal(16,2) COMMENT 'План выручки до возвратов RUB',
  `План_Чеков` UInt32 COMMENT 'План числа завершенных чеков'
)
ENGINE = MergeTree
ORDER BY (`Месяц`, `Код_Подразделения`)
COMMENT 'Планы по подразделениям. Месяц × подразделение продажи';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Посещаемость` (
  `Дата` Date COMMENT 'Бизнес-дата',
  `Код_Подразделения` UInt32 COMMENT 'Физический магазин',
  `Посетители` UInt32 COMMENT 'Число визитов, не уникальных людей'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата`)
ORDER BY (`Дата`, `Код_Подразделения`)
COMMENT 'Визиты в физические магазины. Одна строка на магазин и день';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`Отзывы_клиентов` (
  `Код_Отзыва` UInt64 COMMENT 'Ключ отзыва',
  `Код_Чека` UInt64 COMMENT 'Выполненная покупка',
  `Дата_Отзыва` Date COMMENT 'Дата отзыва не раньше покупки',
  `Код_Подразделения` UInt32 COMMENT 'Оцениваемое подразделение',
  `Код_Клиента` UInt32 COMMENT 'Автор отзыва',
  `Оценка` UInt8 COMMENT 'Оценка 1–5',
  `Тема` LowCardinality(String) COMMENT 'Контрольная тема для экспериментов по текстам',
  `Текст` String COMMENT 'Синтетический текст с одинаковым смыслом RU/EN'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`Дата_Отзыва`)
ORDER BY (`Дата_Отзыва`, `Код_Отзыва`)
COMMENT 'Парные синтетические отзывы. Один отзыв о выполненной покупке';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`hh_vacancies` (
  `id` String COMMENT 'Идентификатор источника; повторы строк допускаются',
  `name` Nullable(String) COMMENT 'Название вакансии',
  `area` Nullable(String) COMMENT 'Населенный пункт вакансии в исходном представлении',
  `url` Nullable(String) COMMENT 'Технический URL источника, сохраняется без перевода',
  `alternate_url` Nullable(String) COMMENT 'Публичный URL вакансии, сохраняется без перевода',
  `requirement` Nullable(String) COMMENT 'Требования к кандидату; возможна HTML-разметка',
  `responsibility` Nullable(String) COMMENT 'Должностные обязанности; возможна HTML-разметка',
  `description` Nullable(String) COMMENT 'Полное описание вакансии; HTML-теги сохраняются',
  `employer` Nullable(String) COMMENT 'Название работодателя из источника',
  `experience` Nullable(String) COMMENT 'Текстовое требование к опыту работы',
  `employment` Nullable(String) COMMENT 'Тип занятости в исходном представлении',
  `schedule` Nullable(String) COMMENT 'Режим или график работы',
  `published_at` Nullable(DateTime) COMMENT 'Время публикации вакансии в источнике, если известно',
  `created_at` Nullable(DateTime) COMMENT 'Время создания вакансии в источнике, если известно',
  `salary_from` Nullable(Float64) COMMENT 'Нижняя граница зарплаты в salary_currency; NULL если неизвестна',
  `salary_to` Nullable(Float64) COMMENT 'Верхняя граница зарплаты в salary_currency; NULL если неизвестна',
  `salary_currency` Nullable(String) COMMENT 'Исходный код валюты зарплаты; не обязательно RUB',
  `salary_gross` Nullable(Bool) COMMENT 'TRUE — сумма до налогов, FALSE — после; NULL — неизвестно',
  `search_query` Nullable(String) COMMENT 'Поисковая фраза, использованная при сборе записи',
  `area_id` Nullable(Int32) COMMENT 'Технический код населенного пункта в источнике',
  `parsed_date` DateTime COMMENT 'Время сбора записи; не дата публикации и не актуальность вакансии',
  `source` Nullable(String) COMMENT 'Техническая метка происхождения; без перевода'
)
ENGINE = MergeTree
ORDER BY (parsed_date, id)
SETTINGS index_granularity = 8192
COMMENT 'Исходные HR-записи';

CREATE TABLE IF NOT EXISTS `retail_data_ru`.`hh_resumes` (
  `id` String COMMENT 'Идентификатор источника; повторы строк допускаются',
  `title` Nullable(String) COMMENT 'Название резюме или желаемой должности',
  `url` Nullable(String) COMMENT 'Технический URL источника, сохраняется без перевода',
  `specialization` Array(Nullable(String)) COMMENT 'Массив специализаций; элементы могут быть NULL',
  `last_company` Nullable(String) COMMENT 'Последняя указанная компания',
  `last_position` Nullable(String) COMMENT 'Последняя указанная должность',
  `last_experience_description` Nullable(String) COMMENT 'Описание последнего опыта работы; может содержать персональные сведения',
  `last_company_experience_period` Nullable(String) COMMENT 'Текст периода работы в последней компании, не числовой стаж',
  `skills` Array(String) COMMENT 'Массив навыков; технические термины без кириллицы сохраняются',
  `education` Array(String) COMMENT 'Массив сведений об образовании',
  `courses` Array(String) COMMENT 'Массив курсов и дополнительного обучения',
  `salary` Nullable(String) COMMENT 'Исходное текстовое ожидание зарплаты; не приводить к числу без разбора',
  `age` Nullable(Int32) COMMENT 'Возраст из источника; не используется как критерий ранжирования',
  `total_experience` Nullable(String) COMMENT 'Исходное текстовое описание общего опыта',
  `experience_months` Nullable(Int32) COMMENT 'Общий опыт в месяцах, если указан; NULL не равно нулю',
  `location` Nullable(String) COMMENT 'Местоположение кандидата в источнике',
  `gender` Nullable(String) COMMENT 'Исходное поле пола; не используется как критерий ранжирования',
  `applicant_status` Nullable(String) COMMENT 'Статус поиска работы на момент сбора',
  `search_query` Nullable(String) COMMENT 'Поисковая фраза, использованная при сборе записи',
  `parsed_date` DateTime COMMENT 'Время сбора записи; не дата публикации и не актуальность вакансии',
  `source` Nullable(String) COMMENT 'Техническая метка происхождения; без перевода'
)
ENGINE = MergeTree
ORDER BY (parsed_date, id)
SETTINGS index_granularity = 8192
COMMENT 'Исходные HR-записи';
