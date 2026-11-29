"""Синхронизация EN с принятой RU v2 без повторной генерации фактов."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.request import build_opener,install_opener,ProxyHandler,Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from ch import ClickHouse,qi
from schema import TABLES
BASE=Path(__file__).absolute().parent
TABLE_NAMES=dict(zip(TABLES,['divisions','employees','products','sales','sales_plans','store_traffic','online_orders','inventory']))
FIELDS={
'спр_Подразделения':['division_id','name','parent_id','division_type','territory_id','territory','branch_id','branch','city','format','sales_area','opening_date','closing_date','manager_id'],
'спр_Сотрудники':['employee_id','full_name','division_id','manager_id','position','employment_type','fte','hire_date','termination_date'],
'спр_Товары':['sku','article','size','name','product_group','category','metal','metal_color','fineness','gemstone','collection','weight','base_price','unit_cost'],
'Продажи_full':['date','timestamp_msk','division_id','line_id','sale_id','receipt_id','line_number','employee_id','sku','quantity','list_price','discount_amount','revenue','cost','channel','operation','order_id','original_line_id','payment_method','campaign'],
'Планы':['date','division_id','offline_revenue_target','online_revenue_target','traffic_target','receipts_target','units_target'],
'Трафик':['date','division_id','hour_msk','visitors'],
'Онлайн заказы':['creation_date','order_id','line_number','division_id','sku','quantity','line_amount','status','completion_date','receipt_id','delivery_method','source'],
'Остатки_исторические':['date','division_id','sku','opening_stock','external_receipts','transfer_in','transfer_out','sold_units','returned_units','on_hand','reserved','available','stock_value']}
TEXT_FIELDS={
'спр_Подразделения':{'Наименование','Вид подразделения','ТД','Филиал','Город','Формат'},
'спр_Сотрудники':{'ФИО Сотрудника','Должность','Вид занятости'},
'спр_Товары':{'Название','Товарная группа','Товарная подгруппа','Вид металла','Цвет металла','Вставка','Коллекция'},
'Продажи_full':{'Канал','Тип операции','Способ оплаты','Акция'},
'Онлайн заказы':{'Статус','Способ доставки','Источник заказа'}}
WORDS={
'Компания':'Company','Территория':'Territory','Филиал':'Branch','Магазин':'Store','Склад':'Warehouse','Офис':'Office','ТЦ':'Shopping centre','Улица':'Street','Флагман':'Flagship',
'Генеральный директор':'Chief Executive Officer','Директор территории':'Territory Director','Директор филиала':'Branch Director','Директор магазина':'Store Manager','Начальник склада':'Warehouse Manager','Руководитель службы':'Department Head','Специалист':'Specialist','Старший продавец':'Senior Sales Associate','Продавец-консультант':'Sales Associate','Полная':'Full-time','Неполная':'Part-time',
'Украшения':'Jewellery','Кольца':'Rings','Серьги':'Earrings','Цепи':'Chains','Браслеты':'Bracelets','Подвески':'Pendants','Золото':'Gold','Серебро':'Silver','Желтый':'Yellow','Белый':'White','Красный':'Red','Без вставки':'No gemstone','Фианит':'Cubic zirconia','Бриллиант':'Diamond','Жемчуг':'Pearl',
'Розница':'Offline','Онлайн':'Online','Продажа':'Sale','Возврат':'Return','Карта':'Card','СБП':'Fast payment system','Наличные':'Cash','Рассрочка':'Instalments',
'Выдан':'Fulfilled','Отменен':'Cancelled','В обработке':'Processing','Самовывоз':'Pickup','Курьер':'Courier','Сайт':'Website','Приложение':'Mobile app',
'Неделя признаний':'Week of affection','Подарки февраля':'February gifts','Весенняя искра':'Spring sparkle','Майский свет':'May light','Майская коллекция':'May collection','Летний свет':'Summer light','Ноябрьские огни':'November lights','Новогоднее сияние':'New Year glow','Большая ноябрьская распродажа':'Big November sale'}
RUS='абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
LAT=['a','b','v','g','d','e','yo','zh','z','i','y','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya']
TRANS=dict(zip(RUS,LAT));TRANS.update({k.upper():v.capitalize() for k,v in list(TRANS.items())})
def romanize(text):return ''.join(TRANS.get(c,c) for c in text)
def translate(value):
    if value is None:return None
    if value in WORDS:return WORDS[value]
    phrases={'Ювелирная сеть':'Jewellery chain','вымышленная компания':'synthetic company','Вымышленная территория':'Fictional territory','Вымышленный филиал':'Fictional branch','Вымышленный город':'Fictional city','Центральный склад':'Central warehouse','Служба':'Department','Аналитика':'Analytics','Финансы':'Finance','Кадровая служба':'Human Resources','Салон':'Store','Коллекция':'Collection',' свет':' light'}
    for a,b in sorted({**WORDS,**phrases}.items(),key=lambda x:-len(x[0])):value=value.replace(a,b)
    return romanize(value)
def literal(x):return "'"+x.replace('\\','\\\\').replace("'","\\'")+"'"
def client():
    install_opener(build_opener(ProxyHandler({})))
    r=subprocess.run(['docker','inspect','--format','{{json .Config.Env}}','retail_data-clickhouse-1'],capture_output=True,text=True,check=True)
    e=dict(s.split('=',1) for s in json.loads(r.stdout) if '=' in s)
    class SyncClient(ClickHouse):
        def execute(self,sql,data=None):
            if data is not None:return super().execute(sql,data)
            settings=urlencode({'max_query_size':10000000,'max_ast_elements':1000000,'max_expanded_ast_elements':1000000})
            try:
                with urlopen(Request(self.url+'?'+settings,data=sql.encode(),headers=self.headers),timeout=300) as r:return r.read().decode()
            except HTTPError as e:raise RuntimeError(f'ClickHouse HTTP {e.code}; synchronization failed') from None
    ch=SyncClient();ch.url='http://127.0.0.1:18123/'
    ch.headers={'X-ClickHouse-User':e['CLICKHOUSE_USER'],'X-ClickHouse-Key':e['CLICKHOUSE_PASSWORD']};return ch

def fingerprint(ch,db,t,expressions='*'):
    return ch.rows(f'SELECT count() n,toString(sum(cityHash64(tuple({expressions})))) h FROM {qi(db)}.{qi(t)} SETTINGS max_threads=4')[0]
def protected(ch):
    result={}
    for t in TABLES:result['ru/'+t]=fingerprint(ch,'retail_data_ru',t)
    for db in ['retail_data_ru','retail_data_en']:
        for t in ['hh_resumes','hh_vacancies']:result[db+'/'+t]=fingerprint(ch,db,t)
    return result

def translations(ch):
    maps={}
    for table,fields in TEXT_FIELDS.items():
        for field in fields:
            values=[r['v'] for r in ch.rows(f'SELECT DISTINCT {qi(field)} v FROM retail_data_ru.{qi(table)} WHERE {qi(field)} IS NOT NULL')]
            mapping={v:translate(v) for v in values}
            if len(set(mapping.values()))!=len(mapping):
                # Preserve injectivity when two fabricated names romanize identically.
                mapping={v:translate(v)+' ['+hashlib.sha256(v.encode()).hexdigest()[:8]+']' for v in values}
            maps[table+'/'+field]=mapping
    return maps

def expression(field,mapping,reverse=False):
    if not mapping:return qi(field)
    a,b=(list(mapping.values()),list(mapping.keys())) if reverse else (list(mapping.keys()),list(mapping.values()))
    return 'transform('+qi(field)+',['+','.join(map(literal,a))+'],['+','.join(map(literal,b))+'],'+qi(field)+')'

def en_ddl(table,name):
    keys,cols=TABLES[table];fields=FIELDS[table];keymap=dict(zip([x[0] for x in cols],fields))
    definitions=','.join(qi(f)+' '+c[1]+" COMMENT "+literal(f.replace('_',' ')) for f,c in zip(fields,cols))
    partition=' PARTITION BY toYYYYMM('+qi(fields[0])+')' if keys[0] in ('Дата','Дата создания') else ''
    return f'CREATE TABLE retail_data_en.{qi(name)} ({definitions}) ENGINE=MergeTree'+partition+' ORDER BY ('+','.join(qi(keymap[k]) for k in keys)+') COMMENT '+literal('Synthetic retail v2: '+TABLE_NAMES[table])

def sync(ch,check_only=False):
    output=BASE/'output'/'english';output.mkdir(exist_ok=True)
    maps=translations(ch)
    checks={}
    if not check_only:
        existing={r['name'] for r in ch.rows("SELECT name FROM system.tables WHERE database='retail_data_en'")}
        allowed=set(TABLE_NAMES.values())|{'hh_resumes','hh_vacancies','customer_reviews','customers','gemstones','online_order_items','product_variants','promotion_products','promotions','receipts','returns','stock_movements','suppliers'}
        if existing-allowed:raise ValueError('Unknown EN tables; inspect before sync')
        before=protected(ch)
        (output/'protected_before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2))
        for table,en in TABLE_NAMES.items():
            stage='__en_stage__'+en;ch.execute(en_ddl(table,stage))
            expr=','.join(expression(c[0],maps.get(table+'/'+c[0])) for c in TABLES[table][1])
            ch.execute(f'INSERT INTO retail_data_en.{qi(stage)} SELECT {expr} FROM retail_data_ru.{qi(table)} SETTINGS max_threads=4')
            print('Loaded '+en,flush=True)
    for table,en in TABLE_NAMES.items():
        target=en if check_only else '__en_stage__'+en
        reverse=','.join(expression(f,maps.get(table+'/'+c[0]),True) for f,c in zip(FIELDS[table],TABLES[table][1]))
        ru=fingerprint(ch,'retail_data_ru',table);normal=fingerprint(ch,'retail_data_en',target,reverse)
        if ru!=normal:raise AssertionError('RU/EN parity failed: '+en)
        checks[en]=ru
    if not check_only:
        if protected(ch)!=before:raise AssertionError('Protected RU/HH changed')
        for en in TABLE_NAMES.values():ch.execute(f'EXCHANGE TABLES retail_data_en.{qi(en)} AND retail_data_en.{qi("__en_stage__"+en)}')
        # All new facts matched the accepted RU before removal of obsolete EN retail tables.
        for name in existing-set(TABLE_NAMES.values())-{'hh_resumes','hh_vacancies'}:ch.execute(f'DROP TABLE retail_data_en.{qi(name)} SYNC')
        for en in TABLE_NAMES.values():ch.execute(f'DROP TABLE retail_data_en.{qi("__en_stage__"+en)} SYNC')
        if protected(ch)!=before:raise AssertionError('Protected RU/HH changed')
        (output/'translations.json').write_text(json.dumps(maps,ensure_ascii=False,indent=2))
    report={'status':'validated','normalized_fingerprints':checks,'ru_and_hh_unchanged':True,'normalization':'All columns in schema order; English text mapped back to original RU before hashing; IDs/numbers/dates/types unchanged.'}
    (output/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    render(maps)
    print('RU/EN parity verified for all eight tables.',flush=True)

def render(maps):
    folder=BASE/'sql';folder.mkdir(exist_ok=True)
    (folder/'en.sql').write_text(';\n\n'.join(en_ddl(t,TABLE_NAMES[t]) for t in TABLES)+';\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--validate-only',action='store_true');a=p.parse_args();sync(client(),a.validate_only)
