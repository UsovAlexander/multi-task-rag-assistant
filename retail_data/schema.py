"""One source of truth for localized identifiers, comments, DDL and knowledge pages."""
from dataclasses import dataclass
from ch import qi


def bi(value):
    ru, en = value.split('|', 1)
    return {'ru': ru, 'en': en}


@dataclass
class Column:
    key: str
    ru: str
    type: str
    description: dict
    ref: str = ''

    def name(self, lang):
        return self.ru if lang == 'ru' else self.key


def c(key, ru, type_, description, ref=''):
    return Column(key, ru, type_, bi(description), ref)


@dataclass
class Table:
    key: str
    ru: str
    description: dict
    grain: dict
    columns: list
    order: tuple
    date_key: str = ''

    def name(self, lang):
        return self.ru if lang == 'ru' else self.key

    def col(self, key, lang):
        return next(c.name(lang) for c in self.columns if c.key == key)


TABLES = []


def table(key, ru, description, grain, columns, order, date_key=''):
    TABLES.append(Table(key, ru, bi(description), bi(grain), columns, tuple(order.split(',')), date_key))


table('divisions', 'Справочник_Подразделений',
      'Магазины, основной склад и офис компании|Company stores, central warehouse and head office',
      'Одна строка на подразделение|One row per division', [
    c('division_id','Код_Подразделения','UInt32','Уникальный ключ подразделения|Unique division key'),
    c('parent_id','Код_Родителя','Nullable(UInt32)','Родитель в организационной структуре|Parent in the organisation hierarchy','divisions.division_id'),
    c('name','Наименование','String','Название подразделения|Division name'),
    c('kind','Тип','LowCardinality(String)','Магазин, склад или офис|Store, warehouse or office'),
    c('city','Город','LowCardinality(String)','Город расположения|Location city'),
    c('region','Регион','LowCardinality(String)','Управленческий регион|Management region'),
    c('format','Формат','LowCardinality(String)','Торговый центр, улица, склад, офис|Mall, high street, warehouse or office'),
    c('open_date','Дата_Открытия','Date','Дата начала работы; до начала фактов|Opening date; precedes facts'),
], 'division_id')

table('employees','Справочник_Сотрудников','Синтетические сотрудники сети|Synthetic chain employees',
      'Одна строка на сотрудника, текущее назначение|One row per employee, current assignment',[
    c('employee_id','Код_Сотрудника','UInt32','Ключ сотрудника|Employee key'),
    c('division_id','Код_Подразделения','UInt32','Место работы|Assigned division','divisions.division_id'),
    c('full_name','ФИО','String','Вымышленное имя, английская версия — транслитерация|Fictional name, transliterated in English'),
    c('position','Должность','LowCardinality(String)','Должность сотрудника|Employee position'),
    c('hire_date','Дата_Приема','Date','Дата приема до первой продажи|Hire date before first sale'),
    c('monthly_salary','Месячный_Оклад','Decimal(14,2)','Месячный оклад в RUB, не годовой|Monthly salary in RUB, not annual'),
], 'employee_id')

table('suppliers','Справочник_Поставщиков','Вымышленные производители украшений|Fictional jewellery manufacturers',
      'Одна строка на поставщика|One row per supplier',[
    c('supplier_id','Код_Поставщика','UInt32','Ключ поставщика|Supplier key'),
    c('name','Наименование','String','Название вымышленной компании|Fictional company name'),
    c('lead_days','Срок_Поставки_Дней','UInt16','Нормативный срок поставки в днях|Standard replenishment lead time in days'),
], 'supplier_id')

table('gemstones','Справочник_Вставок','Типы ювелирных вставок|Jewellery gemstone types',
      'Одна строка на тип вставки|One row per gemstone type',[
    c('gemstone_id','Код_Вставки','UInt32','Ключ типа вставки|Gemstone type key'),
    c('name','Наименование','String','Название камня|Gemstone name'),
    c('origin','Происхождение','LowCardinality(String)','Природная или синтетическая вставка|Natural or synthetic stone'),
], 'gemstone_id')

table('products','Справочник_Товаров','Модели ювелирных изделий|Jewellery product designs',
      'Одна строка на артикул модели без размера|One row per design article, excluding size',[
    c('product_id','Код_Товара','UInt32','Ключ модели|Design key'),
    c('article','Артикул','String','Артикул; одинаков в RU и EN|Article code; identical in RU and EN'),
    c('name','Наименование','String','Название украшения|Jewellery name'),
    c('category','Категория','LowCardinality(String)','Кольца, серьги, цепи, браслеты, подвески, броши|Rings, earrings, chains, bracelets, pendants, brooches'),
    c('metal','Металл','LowCardinality(String)','Материал изделия|Precious metal'),
    c('fineness','Проба','UInt16','Проба металла в тысячных долях|Metal fineness in parts per thousand'),
    c('collection','Коллекция','LowCardinality(String)','Коллекция дизайна|Design collection'),
    c('supplier_id','Код_Поставщика','UInt32','Производитель|Manufacturer','suppliers.supplier_id'),
    c('gemstone_id','Код_Вставки','Nullable(UInt32)','Тип вставки; NULL без вставок|Stone type; NULL means no stones','gemstones.gemstone_id'),
    c('stone_carat','Вес_Вставок_Карат','Decimal(8,3)','Суммарный вес вставок модели в каратах|Total design gemstone weight in carats'),
    c('description','Описание','String','Текст карточки товара для RAG|Product card text for RAG'),
], 'product_id')

table('product_variants','Варианты_Товаров','Размерные варианты моделей|Size variants of designs',
      'Одна строка на артикул и размер; SKU — единица учета|One row per article and size; SKU is the stock unit',[
    c('variant_id','Код_SKU','UInt32','Ключ размерного варианта|Size variant key'),
    c('product_id','Код_Товара','UInt32','Модель изделия|Product design','products.product_id'),
    c('sku','SKU','String','Уникальный код артикула и размера|Unique article-and-size code'),
    c('size','Размер','String','Размер кольца, длина в см или единый размер|Ring size, length in cm or one size'),
    c('weight_g','Вес_Грамм','Decimal(8,3)','Расчетный вес изделия в граммах|Nominal item weight in grams'),
    c('list_price','Розничная_Цена','Decimal(14,2)','Базовая цена единицы в RUB с НДС|Base unit price in RUB, VAT included'),
    c('unit_cost','Себестоимость','Decimal(14,2)','Учетная себестоимость единицы RUB|Unit accounting cost in RUB'),
], 'variant_id')

table('customers','Справочник_Клиентов','Синтетические обезличенные клиенты|Synthetic anonymous customers',
      'Одна строка на клиента программы лояльности|One row per loyalty customer',[
    c('customer_id','Код_Клиента','UInt32','Ключ клиента; без телефона и email|Customer key; no phone or email'),
    c('alias','Псевдоним','String','Вымышленный псевдоним клиента|Fictional customer alias'),
    c('loyalty_tier','Уровень_Лояльности','LowCardinality(String)','Уровень лояльности|Loyalty tier'),
    c('registered_date','Дата_Регистрации','Date','Дата регистрации до первой покупки|Registration before first purchase'),
], 'customer_id')

table('promotions','Справочник_Акций','Акции компании и срок их действия|Company promotions and validity',
      'Одна строка на акцию|One row per promotion',[
    c('promotion_id','Код_Акции','UInt32','Ключ акции|Promotion key'),
    c('name','Наименование','String','Название акции|Promotion name'),
    c('start_date','Дата_Начала','Date','Первый день включительно|First day inclusive'),
    c('end_date','Дата_Окончания','Date','Последний день включительно|Last day inclusive'),
    c('discount_pct','Скидка_Процент','UInt8','Процент скидки, 0–100|Discount percentage, 0–100'),
    c('terms','Условия','String','Область применения; акции не суммируются|Eligibility; promotions do not stack'),
], 'promotion_id')

table('promotion_products','Товары_Акций','Ассортимент акций|Promotion assortment',
      'Одна строка на акцию и модель|One row per promotion and design',[
    c('promotion_id','Код_Акции','UInt32','Акция|Promotion','promotions.promotion_id'),
    c('product_id','Код_Товара','UInt32','Участвующая модель|Eligible design','products.product_id'),
], 'promotion_id,product_id')

table('online_orders','Онлайн_Заказы','Все онлайн-заказы, включая отмененные|All online orders, including cancellations',
      'Одна строка на заказ, итоговый статус|One row per order, final status',[
    c('order_id','Код_Заказа','UInt64','Ключ заказа|Order key'),
    c('created_at','Дата_Создания',"DateTime('Europe/Moscow')",'Время оформления заказа|Order placement timestamp'),
    c('customer_id','Код_Клиента','UInt32','Клиент|Customer','customers.customer_id'),
    c('division_id','Код_Подразделения','UInt32','Место отгрузки; склад или магазин|Fulfilment warehouse or store','divisions.division_id'),
    c('status','Статус','LowCardinality(String)','Выполнен или отменен|Completed or cancelled'),
    c('delivery_method','Способ_Получения','LowCardinality(String)','Самовывоз или доставка|Pickup or delivery'),
    c('order_amount','Сумма_Заказа','Decimal(14,2)','Сумма строк со скидкой, не самостоятельная выручка|Discounted item total; not additive revenue'),
], 'created_at,order_id', 'created_at')

table('online_order_items','Состав_Онлайн_Заказов','Товарные строки заказов|Online order item lines',
      'Одна строка на позицию заказа|One row per order line',[
    c('order_line_id','Код_Строки_Заказа','UInt64','Уникальный ключ строки|Unique order line key'),
    c('order_id','Код_Заказа','UInt64','Родительский заказ|Parent order','online_orders.order_id'),
    c('variant_id','Код_SKU','UInt32','Размерный вариант|Size variant','product_variants.variant_id'),
    c('quantity','Количество','UInt16','Заказанное количество|Ordered quantity'),
    c('line_amount','Сумма_Строки','Decimal(14,2)','Сумма после скидки RUB|Discounted line amount RUB'),
], 'order_id,order_line_id')

table('receipts','Чеки','Выполненные покупки всех каналов|Completed purchases across channels',
      'Одна строка на чек, не на изделие|One row per receipt, not per item',[
    c('receipt_id','Код_Чека','UInt64','Ключ чека|Receipt key'),
    c('sold_at','Дата_Время',"DateTime('Europe/Moscow')",'Время продажи|Sale timestamp'),
    c('division_id','Код_Подразделения','UInt32','Место продажи/отгрузки|Selling or fulfilment division','divisions.division_id'),
    c('employee_id','Код_Сотрудника','UInt32','Ответственный сотрудник подразделения|Responsible division employee','employees.employee_id'),
    c('customer_id','Код_Клиента','UInt32','Клиент|Customer','customers.customer_id'),
    c('channel','Канал','LowCardinality(String)','Магазин или онлайн|Store or online'),
    c('order_id','Код_Заказа','Nullable(UInt64)','Онлайн-заказ; NULL для офлайна|Online order; NULL for offline','online_orders.order_id'),
], 'sold_at,receipt_id', 'sold_at')

table('sales','Продажи','Проданные изделия всех каналов|Sold items across channels',
      'Одна строка чека по SKU; возвраты отдельно|One receipt line per SKU; returns stored separately',[
    c('sale_id','Код_Продажи','UInt64','Уникальный ключ строки продажи|Unique sale line key'),
    c('receipt_id','Код_Чека','UInt64','Родительский чек|Parent receipt','receipts.receipt_id'),
    c('sale_date','Дата_Продажи','Date','Бизнес-дата продажи|Business date of sale'),
    c('division_id','Код_Подразделения','UInt32','Подразделение продажи, включая склад для доставки|Selling division; warehouse for delivery','divisions.division_id'),
    c('employee_id','Код_Сотрудника','UInt32','Ответственный сотрудник|Responsible employee','employees.employee_id'),
    c('variant_id','Код_SKU','UInt32','Товар и размер через SKU|Product and size via SKU','product_variants.variant_id'),
    c('promotion_id','Код_Акции','Nullable(UInt32)','Примененная акция; не суммируется с другой|Applied promotion; no stacking','promotions.promotion_id'),
    c('quantity','Количество','UInt16','Положительное проданное количество|Positive quantity sold'),
    c('unit_price','Цена_До_Скидки','Decimal(14,2)','Цена единицы до скидки|Pre-discount unit price'),
    c('discount_amount','Сумма_Скидки','Decimal(14,2)','Скидка всей строки RUB|Discount for the entire line RUB'),
    c('revenue','Выручка','Decimal(14,2)','quantity × unit_price − discount_amount, RUB с НДС|quantity × unit_price − discount_amount, RUB including VAT'),
    c('cost_amount','Себестоимость_Строки','Decimal(14,2)','Себестоимость всей строки RUB|Cost of the entire line RUB'),
], 'sale_date,division_id,sale_id', 'sale_date')

table('returns','Возвраты','Синтетические возвраты проданных изделий|Synthetic returns of sold items',
      'Одна строка на возврат строки продажи; не более одного|One return per sale line at most',[
    c('return_id','Код_Возврата','UInt64','Ключ возврата|Return key'),
    c('sale_id','Код_Продажи','UInt64','Исходная строка продажи|Original sale line','sales.sale_id'),
    c('return_date','Дата_Возврата','Date','Дата не раньше продажи|Date on or after sale'),
    c('division_id','Код_Подразделения','UInt32','Подразделение возврата|Receiving division','divisions.division_id'),
    c('variant_id','Код_SKU','UInt32','Возвращенный вариант|Returned variant','product_variants.variant_id'),
    c('quantity','Количество','UInt16','Количество, положительное|Positive returned quantity'),
    c('refund_amount','Сумма_Возврата','Decimal(14,2)','Возвращенная сумма после исходной скидки|Refund after original discount'),
    c('cost_amount','Себестоимость_Возврата','Decimal(14,2)','Возвращенная себестоимость|Reversed cost'),
    c('reason','Причина','LowCardinality(String)','Синтетическая причина; не юридический регламент|Synthetic reason; not a legal policy'),
], 'return_date,return_id', 'return_date')

table('stock_movements','Движения_Товаров','Все изменения физического наличия|All changes in physical stock',
      'Одна строка на изменение SKU в подразделении|One signed SKU change in a division',[
    c('movement_id','Код_Движения','UInt64','Ключ движения|Movement key'),
    c('movement_date','Дата','Date','Бизнес-дата движения|Business movement date'),
    c('division_id','Код_Подразделения','UInt32','Место хранения|Stock location','divisions.division_id'),
    c('variant_id','Код_SKU','UInt32','Размерный вариант|Size variant','product_variants.variant_id'),
    c('kind','Вид_Движения','LowCardinality(String)','Начальное наличие, поставка, перемещение, продажа, возврат|Opening, receipt, transfer, sale, return'),
    c('quantity_delta','Изменение_Количества','Int32','Подписанное изменение; расход отрицательный|Signed change; outbound negative'),
    c('reference_id','Код_Основания','UInt64','sale_id/return_id/transfer_id; 0 для начального наличия|sale_id/return_id/transfer_id; 0 for opening'),
], 'movement_date,division_id,variant_id,movement_id', 'movement_date')

table('inventory','Остатки','История наличия по каждому дню|Daily stock history',
      'Дата × подразделение хранения × SKU; включает нулевые остатки|Date × stock location × SKU; zero balances included',[
    c('snapshot_date','Дата','Date','Снимок на конец дня, не суммировать по датам|End-of-day snapshot; do not sum across dates'),
    c('division_id','Код_Подразделения','UInt32','Магазин или основной склад, не офис|Store or central warehouse, not office','divisions.division_id'),
    c('variant_id','Код_SKU','UInt32','Артикул и размер через Варианты_Товаров|Article and size via product_variants','product_variants.variant_id'),
    c('on_hand','В_Наличии','Int32','Физическое наличие, всегда >= 0|Physical stock, always >= 0'),
    c('reserved','В_Резерве','UInt16','В модели все заказы завершены к концу дня, поэтому 0|All orders finalised within day in this model, hence 0'),
    c('available','Доступно','Int32','on_hand − reserved|on_hand − reserved'),
], 'snapshot_date,division_id,variant_id', 'snapshot_date')

table('sales_plans','Планы_Продаж','Планы по подразделениям|Division sales targets',
      'Месяц × подразделение продажи|Month × selling division',[
    c('month','Месяц','Date','Первый день месяца|First day of month'),
    c('division_id','Код_Подразделения','UInt32','Подразделение|Division','divisions.division_id'),
    c('revenue_target','План_Выручки','Decimal(16,2)','План выручки до возвратов RUB|Gross sales revenue target before returns RUB'),
    c('receipt_target','План_Чеков','UInt32','План числа завершенных чеков|Completed receipt count target'),
], 'month,division_id')

table('store_traffic','Посещаемость','Визиты в физические магазины|Physical store visits',
      'Одна строка на магазин и день|One row per store and day',[
    c('visit_date','Дата','Date','Бизнес-дата|Business date'),
    c('division_id','Код_Подразделения','UInt32','Физический магазин|Physical store','divisions.division_id'),
    c('visitors','Посетители','UInt32','Число визитов, не уникальных людей|Visit count, not unique people'),
], 'visit_date,division_id', 'visit_date')

table('customer_reviews','Отзывы_клиентов','Парные синтетические отзывы|Paired synthetic customer reviews',
      'Один отзыв о выполненной покупке|One review of a completed purchase',[
    c('review_id','Код_Отзыва','UInt64','Ключ отзыва|Review key'),
    c('receipt_id','Код_Чека','UInt64','Выполненная покупка|Completed purchase','receipts.receipt_id'),
    c('review_date','Дата_Отзыва','Date','Дата отзыва не раньше покупки|Review date on or after purchase'),
    c('division_id','Код_Подразделения','UInt32','Оцениваемое подразделение|Reviewed division','divisions.division_id'),
    c('customer_id','Код_Клиента','UInt32','Автор отзыва|Review author','customers.customer_id'),
    c('rating','Оценка','UInt8','Оценка 1–5|Rating from 1 to 5'),
    c('topic','Тема','LowCardinality(String)','Контрольная тема для экспериментов по текстам|Reference topic for text experiments'),
    c('text','Текст','String','Синтетический текст с одинаковым смыслом RU/EN|Synthetic text with equivalent RU/EN meaning'),
], 'review_date,review_id', 'review_date')

SCHEMA = {t.key: t for t in TABLES}


def ddl(table, database, lang):
    def literal(text):
        return "'" + text.replace('\\', '\\\\').replace("'", "\\'") + "'"
    columns = ',\n'.join(f'  {qi(c.name(lang))} {c.type} COMMENT {literal(c.description[lang])}' for c in table.columns)
    partition = f'\nPARTITION BY toYYYYMM({qi(table.col(table.date_key,lang))})' if table.date_key else ''
    order = ', '.join(qi(table.col(key,lang)) for key in table.order)
    return (f'CREATE TABLE IF NOT EXISTS {qi(database)}.{qi(table.name(lang))} (\n{columns}\n)\n'
            f'ENGINE = MergeTree{partition}\nORDER BY ({order})\nCOMMENT {literal(table.description[lang]+". "+table.grain[lang])}')
