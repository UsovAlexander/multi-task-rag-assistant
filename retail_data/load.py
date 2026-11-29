"""Проверенная замена только синтетической розницы retail_data_ru на локальном сервере."""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import ProxyHandler,build_opener,install_opener
from ch import ClickHouse,qi
from schema import TABLES,ddl

BASE=Path(__file__).resolve().parent
DATABASE='retail_data_ru'
PREFIX='__ru_stage__'

def snapshot(ch):
    result={}
    tables=ch.rows("SELECT database,name FROM system.tables WHERE database='retail_data_en' OR (database='retail_data_ru' AND name IN ('hh_resumes','hh_vacancies')) ORDER BY database,name")
    for t in tables:
        result[t['database']+'.'+t['name']]=ch.rows('SELECT count() n,toString(sum(cityHash64(tuple(*)))) h FROM '+qi(t['database'])+'.'+qi(t['name']))[0]
    return result

def validate(ch,manifest,staged=False):
    def t(name):return qi(DATABASE)+'.'+qi((PREFIX if staged else '')+name)
    results={}
    def check(label,query):
        query+=' SETTINGS max_threads=4,max_bytes_before_external_group_by=268435456,max_bytes_before_external_sort=268435456'
        n=int(ch.rows(query)[0]['n']);results[label]=n
        if n:raise AssertionError(f'{label}: {n}')
    for name,(keys,_) in TABLES.items():
        count=ch.count(DATABASE,(PREFIX if staged else '')+name)
        if count!=manifest['row_counts'][name]:raise AssertionError('Row count '+name)
        key_fields=','.join(map(qi,keys))
        check('key_'+name,f'SELECT count() n FROM (SELECT {key_fields} FROM {t(name)} GROUP BY {key_fields} HAVING count()>1)')
    # Факты и справочники: каждая ссылка проверяется независимо.
    refs={
      'Продажи_full':[('КБК','спр_Подразделения','КБК'),('Код товара','спр_Товары','Код товара'),('ID продавца','спр_Сотрудники','ID Сотрудника'),('ID исходной строки','Продажи_full','ID строки')],
      'Онлайн заказы':[('КБК','спр_Подразделения','КБК'),('Код товара','спр_Товары','Код товара')],
      'Остатки_исторические':[('КБК','спр_Подразделения','КБК'),('Код товара','спр_Товары','Код товара')],
      'Планы':[('КБК','спр_Подразделения','КБК')], 'Трафик':[('КБК','спр_Подразделения','КБК')],
      'спр_Сотрудники':[('Код Подразделения','спр_Подразделения','КБК'),('ID руководителя','спр_Сотрудники','ID Сотрудника')],
      'спр_Подразделения':[('Родитель КБК','спр_Подразделения','КБК'),('Код ТД','спр_Подразделения','КБК'),('Код филиала','спр_Подразделения','КБК'),('ID руководителя','спр_Сотрудники','ID Сотрудника')]}
    for table,rr in refs.items():
        for field,target,key in rr:
            check('ref_'+table+'_'+field,f'SELECT count() n FROM {t(table)} WHERE {qi(field)} IS NOT NULL AND {qi(field)} NOT IN (SELECT {qi(key)} FROM {t(target)})')
    sales=t('Продажи_full');stock=t('Остатки_исторические');orders=t('Онлайн заказы')
    check('catalog_articles',f"SELECT abs(toInt64(uniqExact(`Артикул`))-{int(manifest['config']['articles'])}) n FROM {t('спр_Товары')}")
    if manifest['config'].get('cover_catalog'):
        check('store_catalog_coverage',f"SELECT count() n FROM {t('спр_Товары')} WHERE `Код товара` NOT IN (SELECT `Код товара` FROM {stock} WHERE `Дата`=toDate('{manifest['config']['end_date']}') AND `КБК`!='WH-001')")

    check('sales_arithmetic',f'SELECT count() n FROM {sales} WHERE `Выручка`!=`Количество`*`Цена без скидки`-`Скидка в руб.` OR (`Тип операции`=\'Продажа\' AND (`Количество`<=0 OR `ID исходной строки` IS NOT NULL)) OR (`Тип операции`=\'Возврат\' AND (`Количество`>=0 OR `ID исходной строки` IS NULL))')
    check('employment',f'SELECT count() n FROM {sales} s INNER JOIN {t("спр_Сотрудники")} e ON s.`ID продавца`=e.`ID Сотрудника` WHERE s.`КБК`!=e.`Код Подразделения` OR s.`Дата`<e.`Дата Приема` OR (e.`Дата Увольнения` IS NOT NULL AND s.`Дата`>e.`Дата Увольнения`)')
    check('returns',f'SELECT count() n FROM {sales} r INNER JOIN {sales} s ON r.`ID исходной строки`=s.`ID строки` WHERE r.`Тип операции`=\'Возврат\' AND (r.`Дата`<=s.`Дата` OR r.`Количество`!=-s.`Количество` OR r.`Выручка`!=-s.`Выручка` OR r.`Код товара`!=s.`Код товара` OR r.`КБК`!=s.`КБК` OR r.`Канал`!=s.`Канал`)')
    check('no_duplicate_returns',f'SELECT count() n FROM (SELECT `ID исходной строки` FROM {sales} WHERE `Тип операции`=\'Возврат\' GROUP BY `ID исходной строки` HAVING count()>1)')
    check('stock_arithmetic',f'SELECT count() n FROM {stock} WHERE `Остаток`!=`Остаток на начало`+`Поступление`+`Перемещение приход`-`Перемещение расход`-`Продано`+`Возвращено` OR `Доступно`!=`Остаток`-`Резерв` OR `Доступно`<0 OR `Резерв`<0 OR least(`Поступление`,`Перемещение приход`,`Перемещение расход`,`Продано`,`Возвращено`)<0')
    check('stock_continuity',f'''SELECT count() n FROM (SELECT `Дата`,`Остаток на начало`, lagInFrame(`Остаток`,1,-1) OVER (PARTITION BY `КБК`,`Код товара` ORDER BY `Дата` ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) prev FROM {stock}) WHERE prev>=0 AND prev!=`Остаток на начало`''')
    check('stock_cost',f'SELECT count() n FROM {stock} s INNER JOIN {t("спр_Товары")} p ON s.`Код товара`=p.`Код товара` WHERE s.`Стоимость остатка`!=s.`Остаток`*p.`Стоимость единицы`')
    check('balanced_transfers',f'SELECT count() n FROM (SELECT `Дата`,`Код товара` FROM {stock} GROUP BY `Дата`,`Код товара` HAVING sum(`Перемещение приход`)!=sum(`Перемещение расход`))')
    check('stock_matches_sales',f'''SELECT count() n FROM (SELECT d,k,p,sum(sold) a,sum(returned) b FROM (
        SELECT `Дата` d,`КБК` k,`Код товара` p,toInt64(`Продано`) sold,toInt64(`Возвращено`) returned FROM {stock}
        UNION ALL SELECT `Дата`,`КБК`,`Код товара`,-toInt64(greatest(`Количество`,0)),-toInt64(greatest(-`Количество`,0)) FROM {sales}
    ) GROUP BY d,k,p HAVING a!=0 OR b!=0)''')
    check('orders_match_sales',f'''SELECT count() n FROM (SELECT o,p,sum(q) qty,sum(v) amount FROM (
        SELECT `Номер ОЗ` o,`Код товара` p,toInt64(`Количество`) q,`Сумма позиции` v FROM {orders} WHERE `Статус`='Выдан'
        UNION ALL SELECT assumeNotNull(`Номер ОЗ`),`Код товара`,-toInt64(`Количество`),-`Выручка` FROM {sales} WHERE `Тип операции`='Продажа' AND `Канал`='Онлайн'
    ) GROUP BY o,p HAVING qty!=0 OR amount!=0)''')
    check('order_status_dates',f'''SELECT count() n FROM {orders} WHERE (`Статус`='В обработке' AND (`Дата завершения` IS NOT NULL OR `Номер чека` IS NOT NULL)) OR (`Статус`='Выдан' AND (`Дата завершения` IS NULL OR `Номер чека` IS NULL)) OR (`Статус`='Отменен' AND (`Дата завершения` IS NULL OR `Номер чека` IS NOT NULL)) OR `Дата завершения`<`Дата создания` OR `Дата завершения`>toDate('{manifest['config']['end_date']}')''')
    check('reserve_events',f'''SELECT count() n FROM (SELECT d,k,p,sum(change) delta FROM (
        SELECT `Дата` d,`КБК` k,`Код товара` p,toInt64(`Резерв`)-lagInFrame(toInt64(`Резерв`),1,0) OVER (PARTITION BY `КБК`,`Код товара` ORDER BY `Дата` ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) change FROM {stock}
        UNION ALL SELECT `Дата создания`,`КБК`,`Код товара`,-toInt64(`Количество`) FROM {orders}
        UNION ALL SELECT assumeNotNull(`Дата завершения`),`КБК`,`Код товара`,toInt64(`Количество`) FROM {orders} WHERE `Дата завершения` IS NOT NULL
    ) GROUP BY d,k,p HAVING delta!=0)''')
    check('traffic_grid',f'SELECT count() n FROM (SELECT `Дата`,`КБК` FROM {t("Трафик")} GROUP BY `Дата`,`КБК` HAVING count()!=12 OR min(`Час МСК`)!=10 OR max(`Час МСК`)!=21)')
    check('traffic_sales_conversion',f'''SELECT count() n FROM (SELECT `Дата`,`КБК`,uniqExact(`Номер чека`) checks FROM {sales} WHERE `Канал`='Розница' AND `Тип операции`='Продажа' GROUP BY `Дата`,`КБК`) s LEFT JOIN (SELECT `Дата`,`КБК`,sum(`Количество`) visitors FROM {t('Трафик')} GROUP BY `Дата`,`КБК`) v USING (`Дата`,`КБК`) WHERE checks>visitors''')
    end=manifest['config']['end_date'];start=manifest['config']['start_date']
    for name in ['Планы','Трафик']:
        check('date_grid_'+name,f'''SELECT count() n FROM {t('спр_Подразделения')} d LEFT JOIN (SELECT `КБК`,uniqExact(`Дата`) days FROM {t(name)} GROUP BY `КБК`) x ON d.`КБК`=x.`КБК` WHERE d.`Вид подразделения`='Магазин' AND x.days!=greatest(0,dateDiff('day',greatest(d.`Дата открытия`,toDate('{start}')),toDate('{end}'))+1)''')
    nodes=ch.rows(f'SELECT `КБК` id,`Родитель КБК` parent,`Вид подразделения` kind FROM {t("спр_Подразделения")}')
    by_id={n['id']:n for n in nodes}
    if sum(n['kind']=='Магазин' for n in nodes)<100:raise AssertionError('Too few stores')
    if ch.count(DATABASE,(PREFIX if staged else '')+'спр_Сотрудники')<1000:raise AssertionError('Too few employees')
    for node in nodes:
        seen=set();current=node
        while current['parent'] is not None:
            if current['id'] in seen:raise AssertionError('Cycle')
            seen.add(current['id']);current=by_id[current['parent']]
        if current['kind']!='Компания':raise AssertionError('Wrong root')
    return results

def replace(ch,output):
    """Пересборка существующей v2 с архивом фактических таблиц и EXCHANGE."""
    if urlparse(ch.url).hostname not in ('localhost','127.0.0.1','::1'):
        raise ValueError('Разрешен только локальный демонстрационный сервер')
    m=json.loads((output/'manifest.json').read_text())
    if m['schema_version']!=2 or m['language']!='ru' or m['config']['database']!=DATABASE:
        raise ValueError('Wrong manifest')
    actual={r['name'] for r in ch.rows("SELECT name FROM system.tables WHERE database='retail_data_ru'")}
    if actual!=set(TABLES)|{'hh_resumes','hh_vacancies'}:
        raise ValueError('Unexpected tables; inspect database before replacement')
    if ch.rows("SELECT engine FROM system.databases WHERE name='retail_data_ru'")[0]['engine']!='Atomic':
        raise ValueError('Replacement requires Atomic database')
    for table in TABLES:
        if hashlib.sha256((output/(table+'.jsonl.gz')).read_bytes()).hexdigest()!=m['files'][table]:
            raise ValueError('Checksum '+table)
    def retail_state():
        return {table:ch.rows(f'SELECT count() n,toString(sum(cityHash64(tuple(*)))) h FROM {qi(DATABASE)}.{qi(table)}')[0] for table in TABLES}
    before=snapshot(ch);original=retail_state()
    backup=output/'previous-ru'
    backup.mkdir(exist_ok=False)
    (output/'protected_before.json').write_text(json.dumps(before,indent=2))
    # Потоковая копия фактической старой розницы, без HH; исходные таблицы еще не меняются.
    from urllib.request import Request,urlopen
    backup_meta={}
    for table in TABLES:
        path=backup/(table+'.jsonl.gz')
        statement=ch.rows(f'SHOW CREATE TABLE {qi(DATABASE)}.{qi(table)}')[0]['statement']
        query=f'SELECT * FROM {qi(DATABASE)}.{qi(table)} FORMAT JSONCompactEachRow'
        with urlopen(Request(ch.url,data=query.encode(),headers=ch.headers),timeout=300) as response,gzip.open(path,'wb',compresslevel=1) as target:
            while True:
                block=response.read(1024*1024)
                if not block:break
                target.write(block)
        backup_meta[table]={'ddl':statement,'fingerprint':original[table],'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (backup/'manifest.json').write_text(json.dumps(backup_meta,ensure_ascii=False,indent=2)+'\n')
    if retail_state()!=original:raise ValueError('Original data changed while backing up')
    plan={'database':DATABASE,'replace':list(TABLES),'backup':backup.name,'preserve':list(before)}
    (output/'publish_plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
    for table in TABLES:
        ch.execute(ddl(table,name=PREFIX+table))
        with gzip.open(output/(table+'.jsonl.gz'),'rb') as f:
            batch=[]
            for line in f:
                batch.append(line)
                if len(batch)==20000:
                    ch.execute(f'INSERT INTO {qi(DATABASE)}.{qi(PREFIX+table)} FORMAT JSONCompactEachRow',b''.join(batch));batch=[]
            if batch:ch.execute(f'INSERT INTO {qi(DATABASE)}.{qi(PREFIX+table)} FORMAT JSONCompactEachRow',b''.join(batch))
        print('Загружена '+table,flush=True)
    checks=validate(ch,m,staged=True)
    if snapshot(ch)!=before or retail_state()!=original:
        raise AssertionError('Existing data changed before replacement')
    exchanged=[]
    for table in TABLES:
        ch.execute(f'EXCHANGE TABLES {qi(DATABASE)}.{qi(table)} AND {qi(DATABASE)}.{qi(PREFIX+table)}')
        exchanged.append(table)
        (output/'exchange_progress.json').write_text(json.dumps(exchanged,ensure_ascii=False))
    if snapshot(ch)!=before:raise AssertionError('Protected data changed')
    # Старые таблицы сохранены под временными именами до завершения всех обменов.
    for table in TABLES:ch.execute(f'DROP TABLE {qi(DATABASE)}.{qi(PREFIX+table)} SYNC')
    report={'status':'validated','row_counts':m['row_counts'],'checks':checks,'protected_unchanged':snapshot(ch)==before,'protected_tables':len(before),'backup':str(backup)}
    if not report['protected_unchanged']:raise AssertionError('Protected data changed')
    (output/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    (BASE/'output'/'current-ru.json').write_text(json.dumps({'schema_version':2,'dataset_path':os.path.relpath(output.resolve(),BASE),'language':'ru'},indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['replace','validate'])
    connection=p.add_mutually_exclusive_group(required=True)
    connection.add_argument('--env-file')
    connection.add_argument('--container',choices=['retail_data-clickhouse-1'])
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.output is None:
        current=BASE/'output'/'current-ru.json'
        args.output=BASE/json.loads(current.read_text())['dataset_path'] if current.exists() else BASE/'output'/'current'
    install_opener(build_opener(ProxyHandler({})))
    ch=ClickHouse(args.env_file)
    if args.container:
        # Credentials remain in process memory; never print or write Config.Env.
        result=subprocess.run(['docker','inspect','--format','{{json .Config.Env}}',args.container],capture_output=True,check=True,text=True)
        settings=dict(line.split('=',1) for line in json.loads(result.stdout) if '=' in line)
        ch.url='http://127.0.0.1:18123/'
        ch.headers={'X-ClickHouse-User':settings['CLICKHOUSE_USER'],'X-ClickHouse-Key':settings['CLICKHOUSE_PASSWORD']}
    if args.action=='replace':replace(ch,args.output)
    else:print(json.dumps(validate(ch,json.loads((args.output/'manifest.json').read_text())),ensure_ascii=False,indent=2))
