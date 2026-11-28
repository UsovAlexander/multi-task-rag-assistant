"""Generate self-contained, linked RU/EN company HTML documents and schema metadata."""
import html
import json
import re
from pathlib import Path
from schema import TABLES, SCHEMA, ddl
from hr_fields import describe

BASE=Path(__file__).resolve().parent


def esc(value):return html.escape(str(value))


TEXT={
 'company':('О компании и данных','Company and data',
  'Аврора — вымышленная ювелирная сеть в России. Салоны, основной склад и офис представлены в справочнике подразделений. Все розничные данные синтетические. Валюта RUB, бизнес-часовой пояс Europe/Moscow. Английская база описывает ту же компанию, а не отдельный рынок. Имена сотрудников вымышлены; контакты клиентов не моделируются.',
  'Aurora is a fictional jewellery retailer in Russia. Stores, the central warehouse and head office are listed in the divisions catalogue. All retail data is synthetic. Currency is RUB; business time zone is Europe/Moscow. The English database represents the same company, not a separate market. Employee names are fictional; customer contact details are not modelled.'),
 'metrics':('Словарь показателей','Metric dictionary',
  'Выручка до возвратов = сумма поля Выручка из Продажи. Чистая выручка = продажи за период минус Сумма_Возврата за даты возвратов в том же периоде. Валовая прибыль = чистая выручка минус себестоимость продаж плюс себестоимость возвратов. Это управленческие суммы в RUB с НДС, не налоговая прибыль. Средний чек = выручка до возвратов / число различных чеков. UPT = количество изделий / число чеков. ASP = выручка / количество изделий. Конверсия = число офлайн-чеков / Посетители; онлайн-чеки в эту формулу не входят. Выполнение плана = выручка до возвратов / План_Выручки. Деление на ноль возвращает NULL. Планы месячные: перед JOIN агрегируйте продажи до месяца и подразделения. Запрещено суммировать месячный план после соединения со строками продаж. Планы специально откалиброваны от синтетических фактов для учебных сценариев, а не являются независимым прогнозом.',
  'Gross sales revenue = SUM(sales.revenue). Net revenue = sales in the period minus returns.refund_amount dated within the same period. Gross profit = net revenue minus sales cost plus returned cost. These are management amounts in RUB including VAT, not tax profit. Average transaction value = gross sales revenue / distinct receipts. UPT = item quantity / receipt count. ASP = revenue / item quantity. Conversion = offline receipts / visitors; online receipts are excluded. Target attainment = gross sales revenue / revenue_target. Division by zero returns NULL. Targets are monthly: aggregate sales to month and division before JOIN. Never sum monthly targets after joining to sale lines. Targets are intentionally calibrated from synthetic actuals for scenarios, not independent forecasts.'),
 'inventory':('Учет остатков и размеров','Inventory and sizing',
  'Артикул обозначает модель украшения; SKU — сочетание модели и размера. Для колец размер числовой, для цепей и браслетов — длина в сантиметрах, для остальных изделий — единый размер. Остатки хранятся на конец каждого календарного дня по всем SKU в каждом магазине и основном складе, включая нулевые значения. В офисе остатков нет. Остаток дня = остаток предыдущего дня + сумма подписанных движений дня. Начальное наличие записывается движением в первый день. Доступно = В_Наличии − В_Резерве. В текущей упрощенной модели заказы завершаются в день создания, поэтому резерв на конец дня равен нулю. Нельзя суммировать остатки по разным датам. Перемещение имеет две строки с общим основанием: расход склада и приход магазина; общий баланс сети от перемещения не меняется.',
  'An article identifies a jewellery design; a SKU is the design-and-size combination. Ring sizes are numeric; chain and bracelet sizes are lengths in centimetres; other items use one size. End-of-day inventory covers every SKU in every store and the central warehouse, including zeros. The office holds no stock. Closing stock = previous closing stock + signed movements of the day. Opening stock is recorded as a movement on the first day. Available = on_hand − reserved. This simplified model finalises orders within their creation day, so end-of-day reserved quantity is zero. Never sum stock across different dates. A transfer has two rows with one reference: warehouse outbound and store inbound; it does not change total network stock.'),
 'omnichannel':('Онлайн-заказы, чеки и возвраты','Online orders, receipts and returns',
  'Онлайн_Заказы включают выполненные и отмененные заказы. Их товарные строки хранятся отдельно. Выполненный заказ создает один чек и строки в Продажи; отмененный — не создает продажу и не расходует товар. Заказ — намерение покупки, чек — факт выполнения. Складывать Сумма_Заказа и Выручка нельзя: это двойной учет. Доставка отгружается с основного склада, самовывоз — из магазина. Возвраты положительные по количеству и сумме, но вычитаются из выручки; возврат добавляет товар в остаток. В генераторе допускается один полный возврат строки не позже конца периода. Это модель событий для аналитики, а не юридическая инструкция о допустимости возврата ювелирных изделий.',
  'online_orders includes completed and cancelled orders. Items are stored separately. A completed order creates one receipt and sales lines; cancellation creates no sale or stock outflow. An order is purchase intent, while a receipt is fulfilment. Adding order_amount to revenue double-counts the same purchase. Delivery is fulfilled from the central warehouse, pickup from a store. Return quantities and refunds are positive but deducted from revenue; returned goods increase stock. The generator permits one full return per sale line within the data period. This is an analytical event model, not legal guidance on jewellery return rights.'),
 'promotions':('Правила акций','Promotion rules',
  'Акция действует с Дата_Начала по Дата_Окончания включительно. Только модели из Товары_Акций участвуют в акции. Если подходят несколько акций, применяется одна с максимальным процентом; скидки не суммируются. В Продажи сохраняются цена до скидки и скидка всей строки. Выручка = Количество × Цена_До_Скидки − Сумма_Скидки. Товар без акции имеет NULL в Код_Акции. Доля продаж по акции должна рассчитываться по строкам продажи, а не числу записей справочника. Сравнение периодов до и после акции не доказывает ее причинный эффект.',
  'A promotion is active from start_date through end_date inclusive. Only designs in promotion_products are eligible. If several promotions apply, use the single highest discount; discounts do not stack. Sales stores pre-discount unit price and total line discount. revenue = quantity × unit_price − discount_amount. A non-promotional sale has NULL promotion_id. Promotional revenue share is calculated from sales lines, not promotion catalogue row counts. Comparing periods before and after a promotion does not establish causality.'),
 'quality':('Характеристики ювелирных изделий','Jewellery specifications',
  'Карточка модели содержит категорию, металл, пробу, коллекцию, поставщика, тип вставки и суммарный вес вставок в каратах. Вес готового изделия зависит от размерного варианта и указан в граммах. Проба — тысячные доли металла, а не караты вставок. Золото и серебро не следует объединять как одинаковый материал. Отсутствие вставки задается NULL, а не неизвестным камнем. Все характеристики синтетические. Поштучные серийные номера, УИН, сертификаты отдельных камней, налоговый учет и интеграция с отраслевыми государственными системами в этот этап не входят. Нельзя обещать характеристики, которых нет в карточке.',
  'A design card contains category, metal, fineness, collection, supplier, gemstone type and total gemstone weight in carats. Finished item weight depends on the size variant and is measured in grams. Fineness is parts per thousand of metal, not gemstone carats. Gold and silver are distinct materials. NULL gemstone means no stone, not an unknown gemstone. All specifications are synthetic. Individual serial numbers, regulatory identifiers, individual stone certificates, tax accounting and sector-specific government integrations are outside this stage. Do not invent specifications absent from the card.'),
 'reviews':('Отзывы и совместный анализ','Reviews and combined analysis',
  'Отзывы_клиентов привязаны к выполненному чеку и подразделению. Оценка принимает значения 1–5. Тема — контрольная синтетическая метка для оценки анализа текста; при эксперименте классификации ее нельзя передавать модели как вход. Русский и английский отзывы имеют одинаковые ID и смысл. Магазин 2 имеет искусственно повышенную долю жалоб на обслуживание и более слабые продажи; магазин 1 имеет более сильные продажи. Эти сценарные зависимости служат проверке запросов, но не доказывают причинность в реальной компании. Отзывы не являются репрезентативной выборкой всех покупателей.',
  'customer_reviews links to a completed receipt and division. Ratings range from 1 to 5. Topic is a synthetic reference label for evaluating text analysis; do not expose it to a classifier as input. Russian and English reviews have matching IDs and meaning. Store 2 intentionally has more service complaints and weaker sales; Store 1 has stronger sales. These designed associations support query tests, not real-world causal claims. Reviews are not representative of all customers.'),
 'hr':('Вакансии, резюме и доступ','Vacancies, resumes and access',
  'hh_vacancies и hh_resumes в русской базе — точные копии одноименных исходных таблиц, а не синтетические данные ювелирной сети. Состав может относиться к другим компаниям и профессиям. Повторы ID сохраняются; для поиска нужна отдельная стратегия дедупликации. В английской базе схема и технические поля сохраняются, человеческие тексты переводятся локальной моделью с кэшем; это машинный перевод без ручной проверки каждой записи. Пока перевод не завершен, английские HR-таблицы не публикуются как готовые. URL, ID, даты, числа и NULL не переводятся. Тексты и контакты HR не включаются в HTML-корпус и Git. Сопоставление кандидатов требует отдельной разметки; одинаковые ID не являются метками соответствия вакансии.',
  'hh_vacancies and hh_resumes in the Russian database are exact copies of source tables, not synthetic jewellery workforce data. They may cover other employers and occupations. Duplicate IDs are preserved; retrieval needs an explicit deduplication policy. The English database retains schemas and technical fields while human-readable content is translated locally with a cache; this is machine translation without review of every record. Incomplete English HR translation is not published as complete. URLs, IDs, dates, numbers and NULL are preserved. HR text and contacts are excluded from HTML knowledge and Git. Candidate matching needs separate relevance labels; matching IDs do not define job relevance.'),
 'data-contract':('Контракт данных и ограничения','Data contract and limitations',
  'Каждый синтетический факт генерируется один раз, затем локализуется для RU и EN без повторного случайного выбора. В обеих базах одинаковы ключи, даты, суммы и связи. Названия обычных таблиц и полей локализованы; структура HH сохраняется как исключение для точного копирования. Код валюты RUB, SKU и числовые размеры — технические значения, не переводятся. Схема MergeTree аналитическая: уникальность и внешние ключи проверяет валидатор, а не ограничения СУБД. Назначения сотрудников фиксированы; история кадровых переводов и изменение цены во времени вне модели. Денежные суммы хранятся Decimal с двумя знаками. Валюта и календарь одинаковы в языковых версиях.',
  'Each synthetic fact is generated once, then localised to RU and EN without resampling. Keys, dates, amounts and relationships match. Ordinary table and column names are localised; HH schemas are the exception to preserve exact copying. Currency code RUB, SKU and numeric sizes are technical values, not translated. MergeTree is an analytical schema: uniqueness and foreign keys are checked by the validator, not database constraints. Employee assignments are fixed; transfer history and temporal price changes are outside the model. Money uses Decimal with two decimal places. Both languages use the same currency and calendar.'),
}

CSS='''*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#172b4d;font:15px/1.65 system-ui,-apple-system,sans-serif}header{background:#13233c;color:#fff;padding:17px 30px;display:flex;justify-content:space-between;gap:16px}header a{color:#bfe2ff}aside{position:fixed;top:63px;bottom:0;width:252px;background:#fff;border-right:1px solid #dfe5ef;padding:26px 20px;overflow:auto}aside a{display:block;padding:6px 9px;color:#42526e;text-decoration:none;border-radius:5px}aside a:hover{background:#eef3ff;color:#0052cc}main{margin:30px 34px 60px 285px;max-width:1120px;background:white;padding:34px 42px;border:1px solid #e0e5ee;border-radius:10px;box-shadow:0 4px 24px #16243c06}h1{font-size:30px;line-height:1.3;letter-spacing:-.5px}h2{font-size:22px;margin-top:32px}a{color:#0756b9}table{border-collapse:collapse;width:100%;font-size:13px;display:block;overflow-x:auto}td,th{border:1px solid #dde3ee;padding:11px;text-align:left;vertical-align:top}th{background:#f2f5fa}code,pre{font-family:ui-monospace,monospace}code{background:#f1f4f9;padding:2px 5px;border-radius:3px}pre{background:#102139;color:#e0edff;padding:20px;overflow:auto;border-radius:7px}small,.muted{color:#6b778c}.badge{display:inline-block;background:#e8f4ef;color:#146742;font-size:12px;padding:3px 10px;border-radius:5px;margin-right:6px}.callout{border-left:4px solid #3277db;background:#eef5ff;padding:16px 20px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.card{border:1px solid #dfe5ef;border-radius:8px;padding:20px}.card strong{display:block;margin-bottom:6px}svg{width:100%;height:auto}footer{margin-top:32px;border-top:1px solid #ddd;padding-top:15px;font-size:12px}@media(max-width:900px){aside{position:static;width:auto;max-height:220px}main{margin:20px;padding:24px}header{padding:15px}}'''


def render(config):
    root=BASE/'knowledge';(BASE/'sql').mkdir(exist_ok=True)
    catalog=[]
    manifest=BASE/'output'/'hr'/'source_manifest.json'
    hh=json.loads((manifest if manifest.exists() else BASE/'hr_schema.json').read_text())
    for lang in ('ru','en'):
        dest=root/lang;dest.mkdir(parents=True,exist_ok=True)
        db=config['databases'][lang];other='en' if lang=='ru' else 'ru'
        def pick(ru,en):return ru if lang=='ru' else en
        nav=''.join(f'<a href="{key}.html">{esc(val[0 if lang=="ru" else 1])}</a>' for key,val in TEXT.items())
        nav += '<hr>'+''.join(f'<a href="table-{t.key}.html">{esc(t.name(lang))}</a>' for t in TABLES)
        nav += ''.join(f'<a href="table-{key}.html">{key}</a>' for key in hh)
        def page(slug,title,body,tags):
            docid=f'aurora:{slug}'
            content=(f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                     f'<meta name="document-id" content="{docid}"><meta name="language" content="{lang}"><meta name="schema-version" content="1">'
                     f'<meta name="data-cutoff" content="{config["end_date"]}"><title>{esc(title)} — Aurora</title><style>{CSS}</style></head>'
                     f'<body><header><strong>AURORA / {pick("База знаний компании","Company Knowledge")}</strong><a href="../{other}/{slug}.html">{other.upper()}</a></header>'
                     f'<aside><a href="index.html"><strong>{pick("Главная","Home")}</strong></a><a href="relationships.html">{pick("Схема и связи","Schema and relationships")}</a><a href="examples.html">{pick("Примеры SQL","SQL examples")}</a>{nav}</aside>'
                     f'<main><div class="muted">{pick("Внутренние документы / Аналитика","Internal Documents / Analytics")}</div>'
                     f'<article data-document-id="{docid}" data-language="{lang}" data-source-database="{db}" data-version="1">'
                     f'<h1>{esc(title)}</h1><span class="badge">{lang.upper()}</span><span class="badge">v1</span><span class="badge">{esc(db)}</span>'
                     f'<p class="muted">{pick("Срез данных","Data cutoff")}: {config["end_date"]} · Europe/Moscow · RUB</p>{body}</article>'
                     f'<footer>{pick("Учебная среда. Розничные данные синтетические; HR — отдельный ограниченный источник.","Research environment. Retail data is synthetic; HR is a separate restricted source.")}</footer></main></body></html>')
            path=dest/f'{slug}.html';path.write_text(content)
            catalog.append(dict(document_id=docid,language=lang,title=title,path=f'{lang}/{slug}.html',source_database=db,
                                version=1,data_cutoff=config['end_date'],tags=tags))
        body=f'<p>{pick("Связанные внутренние документы, описание данных и SQL-контракты ювелирной компании.","Linked internal documents, data descriptions and SQL contracts for a jewellery company.")}</p>'
        body+='<div class="grid">'+''.join(f'<div class="card"><strong><a href="{key}.html">{esc(val[0 if lang=="ru" else 1])}</a></strong>{esc(val[2 if lang=="ru" else 3][:140])}…</div>' for key,val in TEXT.items())+'</div>'
        body+=f'<h2>{pick("Параметры среды","Environment")}</h2><p>{config["stores"]} {pick("магазинов","stores")} · {config["products"]} {pick("моделей украшений","jewellery designs")} · {config["start_date"]} — {config["end_date"]}</p>'
        page('index',pick('База знаний ювелирной компании','Jewellery Company Knowledge'),body,['index'])
        for slug,(ru,en,rutext,entext) in TEXT.items():
            body=''.join('<p>'+esc(p)+'</p>' for p in (rutext if lang=='ru' else entext).split('\n\n'))
            body+=f'<h2>{pick("Связанные документы","Related documents")}</h2><ul>'+''.join(f'<li><a href="{key}.html">{esc(val[0 if lang=="ru" else 1])}</a></li>' for key,val in TEXT.items() if key!=slug)+'</ul>'
            body+=f'<p><a href="relationships.html">{pick("Таблицы и связи","Tables and relationships")}</a> · <a href="examples.html">SQL</a></p>'
            page(slug,ru if lang=='ru' else en,body,['policy',slug])
        sql=[];schema=[]
        for t in TABLES:
            statement=ddl(t,db,lang);sql.append(statement+';')
            rows=''
            for col in t.columns:
                ref=''
                if col.ref:
                    target,key=col.ref.split('.')
                    ref=f'<a href="table-{target}.html#{key}">{esc(SCHEMA[target].name(lang))}.{esc(SCHEMA[target].col(key,lang))}</a>'
                rows+=f'<tr id="{col.key}"><td><code>{esc(col.name(lang))}</code></td><td><code>{esc(col.type)}</code></td><td>{esc(col.description[lang])}</td><td>{ref}</td></tr>'
            body=f'<p>{esc(t.description[lang])}</p><div class="callout"><strong>{pick("Гранулярность","Grain")}:</strong> {esc(t.grain[lang])}</div>'
            body+=f'<h2>{pick("Поля","Fields")}</h2><table><tr><th>{pick("Поле","Field")}</th><th>{pick("Тип","Type")}</th><th>{pick("Описание","Description")}</th><th>{pick("Связь","Relation")}</th></tr>{rows}</table>'
            body+=f'<h2>DDL / ClickHouse</h2><pre>{esc(statement)}</pre><p><a href="relationships.html">{pick("Схема связей","Relationships")}</a> · <a href="metrics.html">{pick("Метрики","Metrics")}</a> · <a href="data-contract.html">{pick("Контракт данных","Data contract")}</a></p>'
            page('table-'+t.key,t.name(lang),body,['schema',t.key])
            schema.append({'logical_table':t.key,'table':t.name(lang),'database':db,'grain':t.grain[lang],
                           'fields':[{'logical_field':c.key,'name':c.name(lang),'type':c.type,'description':c.description[lang],'reference':c.ref or None} for c in t.columns]})
        for key,meta in hh.items():
            rows=''.join(f'<tr><td><code>{esc(c["name"])}</code></td><td>{esc(c["type"])}</td><td>{esc(describe(c["name"],lang))}</td></tr>' for c in meta['columns'])
            columns=[]
            for c in meta['columns']:
                description=describe(c['name'],lang).replace("'","\\'")
                columns.append(f'  `{c["name"]}` {c["type"]} COMMENT \'{description}\'')
            tail=meta['ddl_ru'].split('ENGINE = ',1)[1]
            tail=re.sub(r"\s+COMMENT\s+'[^']*'\s*$",'',tail)
            hr_statement=f'CREATE TABLE IF NOT EXISTS `{db}`.`{key}` (\n'+',\n'.join(columns)+'\n)\nENGINE = '+tail
            hr_statement+='\nCOMMENT '+("'Исходные HR-записи'" if lang=='ru' else "'Source HR records; human-readable content translated locally'")
            sql.append(hr_statement+';')
            schema.append({'logical_table':key,'table':key,'database':db,'grain':pick('Одна исходная запись; ID могут повторяться','One source record; IDs may repeat'),
                           'fields':[{'logical_field':c['name'],'name':c['name'],'type':c['type'],'description':describe(c['name'],lang),'reference':None} for c in meta['columns']]})
            page('table-'+key,key,f'<p>{pick("Схема сохранена из источника. Повторы ID допустимы; состав данных не ограничен ювелирной компанией.","Source schema retained. Duplicate IDs are allowed; records are not restricted to jewellery employers.")}</p><table><tr><th>{pick("Поле","Field")}</th><th>{pick("Тип","Type")}</th><th>{pick("Описание","Description")}</th></tr>{rows}</table><h2>DDL / ClickHouse</h2><pre>{esc(hr_statement)}</pre><p><a href="hr.html">{pick("Происхождение, перевод и доступ","Provenance, translation and access")}</a></p>',['schema','hr'])
        (BASE/'sql'/f'{lang}.sql').write_text(f'CREATE DATABASE IF NOT EXISTS `{db}`;\n\n'+'\n\n'.join(sql)+'\n')
        (dest/'schema.json').write_text(json.dumps(schema,ensure_ascii=False,indent=2))
        relations=[]
        for t in TABLES:
            for col in t.columns:
                if col.ref:
                    target,key=col.ref.split('.')
                    relations.append(f'<tr><td><a href="table-{t.key}.html">{esc(t.name(lang))}</a></td><td>{esc(col.name(lang))}</td><td><a href="table-{target}.html">{esc(SCHEMA[target].name(lang))}</a></td><td>{esc(SCHEMA[target].col(key,lang))}</td></tr>')
        svg='<svg viewBox="0 0 960 330" role="img" aria-label="Retail data relationships">'
        boxes=[(20,20,250,80,'products','product_variants'),(355,20,250,80,'receipts','sales'),(690,20,250,80,'online_orders','online_order_items'),(20,200,250,80,'divisions','employees'),(355,200,250,80,'stock_movements','inventory'),(690,200,250,80,'returns','customer_reviews')]
        svg+='<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#6485bb"/></marker></defs>'
        for x1,y1,x2,y2 in [(270,60,355,60),(690,60,605,60),(145,100,145,200),(480,100,480,200),(605,240,690,240),(270,240,355,240)]:svg+=f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#6485bb" stroke-width="2" marker-end="url(#arrow)"/>'
        for x,y,width,height,a,b in boxes:
            svg+=f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="10" fill="#edf3fc" stroke="#a9bfdf"/>'
            for j,key in enumerate([a,b]):svg+=f'<a href="table-{key}.html"><text x="{x+12}" y="{y+29+j*27}" fill="#173f78" font-size="13">{esc(SCHEMA[key].name(lang))}</text></a>'
        svg+='</svg>'
        page('relationships',pick('Схема данных и связи','Data schema and relationships'),svg+f'<p>{pick("Обзор групп таблиц. Точные внешние ключи приведены ниже; стрелки схемы показывают группы связей, не кардинальность.","Table group overview. Exact foreign keys follow below; arrows show groups of relationships, not cardinality.")}</p><table><tr><th>FROM</th><th>KEY</th><th>TO</th><th>KEY</th></tr>'+''.join(relations)+'</table>',['schema','relationships'])
        sales=SCHEMA['sales'];plans=SCHEMA['sales_plans'];inventory=SCHEMA['inventory']
        def column(t,k):return '`'+t.col(k,lang)+'`'
        examples=[
            ('Выручка по подразделениям|Revenue by division',f'SELECT {column(sales,"division_id")}, sum({column(sales,"revenue")}) AS revenue\nFROM `{db}`.`{sales.name(lang)}`\nWHERE {column(sales,"sale_date")} BETWEEN toDate(\'{config["start_date"]}\') AND toDate(\'{config["end_date"]}\')\nGROUP BY {column(sales,"division_id")} ORDER BY revenue DESC LIMIT 20'),
            ('Наличие на последнюю дату|Stock on the latest date',f'SELECT {column(inventory,"division_id")}, sum({column(inventory,"available")}) AS available\nFROM `{db}`.`{inventory.name(lang)}`\nWHERE {column(inventory,"snapshot_date")} = (SELECT max({column(inventory,"snapshot_date")}) FROM `{db}`.`{inventory.name(lang)}`)\nGROUP BY {column(inventory,"division_id")} LIMIT 20')]
        examples.append(('План и факт без размножения плана|Targets versus actuals without target fan-out',
            f'SELECT s.month, s.division_id, s.actual, p.{column(plans,"revenue_target")} AS target,\n'
            f'       s.actual / nullIf(p.{column(plans,"revenue_target")}, 0) AS attainment\n'
            f'FROM (SELECT toStartOfMonth({column(sales,"sale_date")}) AS month,\n'
            f'             {column(sales,"division_id")} AS division_id, sum({column(sales,"revenue")}) AS actual\n'
            f'      FROM `{db}`.`{sales.name(lang)}` GROUP BY month, division_id) s\n'
            f'INNER JOIN `{db}`.`{plans.name(lang)}` p\n'
            f' ON s.month=p.{column(plans,"month")} AND s.division_id=p.{column(plans,"division_id")}\n'
            f'ORDER BY s.month DESC, attainment ASC LIMIT 20'))
        returns=SCHEMA['returns']
        examples.append(('Чистая выручка с возвратами по дате события|Net revenue with returns on their event date',
            f'SELECT sum(amount) AS net_revenue\nFROM (\n'
            f' SELECT {column(sales,"revenue")} AS amount FROM `{db}`.`{sales.name(lang)}`\n'
            f' WHERE {column(sales,"sale_date")} BETWEEN toDate(\'{config["start_date"]}\') AND toDate(\'{config["end_date"]}\')\n'
            f' UNION ALL\n SELECT -{column(returns,"refund_amount")} AS amount FROM `{db}`.`{returns.name(lang)}`\n'
            f' WHERE {column(returns,"return_date")} BETWEEN toDate(\'{config["start_date"]}\') AND toDate(\'{config["end_date"]}\')\n)'))
        orders=SCHEMA['online_orders'];completed=pick('Выполнен','Completed')
        examples.append(('Доля выполненных онлайн-заказов|Online order completion rate',
            f'SELECT count() AS orders, countIf({column(orders,"status")} = \'{completed}\') AS completed,\n'
            f'       completed / nullIf(orders, 0) AS completion_rate\nFROM `{db}`.`{orders.name(lang)}`'))
        products=SCHEMA['products'];variants=SCHEMA['product_variants']
        examples.append(('Выручка по категориям украшений|Jewellery revenue by category',
            f'SELECT p.{column(products,"category")}, sum(s.{column(sales,"revenue")}) AS revenue\n'
            f'FROM `{db}`.`{sales.name(lang)}` s\n'
            f'INNER JOIN `{db}`.`{variants.name(lang)}` v ON s.{column(sales,"variant_id")}=v.{column(variants,"variant_id")}\n'
            f'INNER JOIN `{db}`.`{products.name(lang)}` p ON v.{column(variants,"product_id")}=p.{column(products,"product_id")}\n'
            f'GROUP BY p.{column(products,"category")} ORDER BY revenue DESC LIMIT 20'))
        body=''.join(f'<h2>{esc(title.split("|")[0 if lang=="ru" else 1])}</h2><pre>{esc(query)}</pre>' for title,query in examples)
        page('examples',pick('Примеры SQL-запросов','SQL query examples'),body+'<p><a href="metrics.html">'+pick('Определения показателей','Metric definitions')+'</a></p>',['sql','examples'])
        (dest/'examples.json').write_text(json.dumps([{'question':title.split('|')[0 if lang=='ru' else 1],
            'sql':query,'language':lang,'usage':'knowledge/few-shot; exclude equivalent questions from held-out test'} for title,query in examples],ensure_ascii=False,indent=2))
    (root/'catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2))
    print(f'Knowledge: {len(catalog)} linked RU/EN HTML pages',flush=True)
