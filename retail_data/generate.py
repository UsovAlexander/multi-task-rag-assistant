"""Deterministic bilingual jewellery ledger and end-of-day snapshots, stdlib only."""
import calendar
import datetime as dt
import gzip
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

from schema import SCHEMA, TABLES, bi

BASE = Path(__file__).resolve().parent


def money(kopecks):
    return f'{kopecks // 100}.{kopecks % 100:02d}'


def localize(value, lang):
    return value[lang] if isinstance(value, dict) and set(value) == {'ru','en'} else value


class Writer:
    def __init__(self, output):
        self.output = Path(output)
        if (self.output / 'manifest.json').exists():
            raise ValueError('Dataset already built; use a new --output directory')
        self.handles, self.counts = {}, defaultdict(int)
        for lang in ('ru', 'en'):
            (self.output / lang).mkdir(parents=True, exist_ok=True)
            for t in TABLES:
                self.handles[lang,t.key] = gzip.open(self.output / lang / f'{t.key}.jsonl.gz', 'wt', encoding='utf8')

    def put(self, table, **row):
        t = SCHEMA[table]
        if set(row) != {c.key for c in t.columns}:
            raise ValueError(f'Fields mismatch in {table}: {set(row)}')
        for lang in ('ru','en'):
            out = {c.name(lang): localize(row[c.key],lang) for c in t.columns}
            self.handles[lang,table].write(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n')
        self.counts[table] += 1

    def close(self):
        for f in self.handles.values():
            f.close()


def build(config, output):
    rng = random.Random(config['seed'])
    start, end = (dt.date.fromisoformat(config[k]) for k in ('start_date','end_date'))
    if end < start or config['stores'] < 2 or config['products'] < 6:
        raise ValueError('Require >=2 stores, >=6 products and a nonempty date interval')
    if end > dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).date() and not config.get('allow_future',False):
        raise ValueError('Future-dated actual sales are not allowed')
    n, depot, office = config['stores'], config['stores']+1, config['stores']+2
    w = Writer(output)
    city = [('Москва|Moscow','Центр|Central'),('Санкт-Петербург|Saint Petersburg','Северо-Запад|Northwest'),
            ('Казань|Kazan','Поволжье|Volga'),('Екатеринбург|Yekaterinburg','Урал|Urals'),
            ('Новосибирск|Novosibirsk','Сибирь|Siberia'),('Краснодар|Krasnodar','Юг|South')]
    employees = {}
    names = ['Анна Соколова|Anna Sokolova','Иван Орлов|Ivan Orlov','Мария Волкова|Maria Volkova',
             'Павел Морозов|Pavel Morozov','Елена Лебедева|Elena Lebedeva','Алексей Кузнецов|Alexey Kuznetsov']
    for loc in range(1,office+1):
        isstore = loc <= n
        name = bi(f'Аврора — салон {loc:02d}|Aurora — Store {loc:02d}') if isstore else bi('Основной склад|Central Warehouse') if loc==depot else bi('Головной офис|Head Office')
        w.put('divisions',division_id=loc,parent_id=office if loc!=office else None,name=name,
              kind=bi('Магазин|Store') if isstore else bi('Склад|Warehouse') if loc==depot else bi('Офис|Office'),
              city=bi(city[(loc-1)%len(city)][0]) if isstore else bi('Москва|Moscow'),
              region=bi(city[(loc-1)%len(city)][1]) if isstore else bi('Центр|Central'),
              format=bi('Торговый центр|Shopping mall') if isstore else bi('Склад|Warehouse') if loc==depot else bi('Офис|Office'),
              open_date=str(start-dt.timedelta(days=365+(loc*19))))
        employees[loc] = []
        for j in range(5 if isstore else 3):
            eid=loc*100+j+1;employees[loc].append(eid)
            role = bi('Директор салона|Store manager') if isstore and j==0 else bi('Продавец-консультант|Sales consultant') if isstore else bi('Кладовщик|Warehouse associate') if loc==depot else bi('Аналитик|Analyst')
            nm = bi(names[(loc+j)%len(names)])
            nm = {lang: f'{v} {eid}' for lang,v in nm.items()}
            w.put('employees',employee_id=eid,division_id=loc,full_name=nm,position=role,
                  hire_date=str(start-dt.timedelta(days=90+j)),monthly_salary=money((65000+5000*j)*100))
    for sid in range(1,5):
        w.put('suppliers',supplier_id=sid,name=bi(f'Ювелирная мануфактура {sid}|Jewellery Manufacturer {sid}'),lead_days=7+sid*2)
    for gid,name in enumerate(['Бриллиант|Diamond','Фианит|Cubic zirconia','Сапфир|Sapphire','Жемчуг|Pearl'],1):
        w.put('gemstones',gemstone_id=gid,name=bi(name),origin=bi('Синтетическая|Synthetic') if gid==2 else bi('Природная|Natural'))
    categories = ['Кольца|Rings','Серьги|Earrings','Цепи|Chains','Браслеты|Bracelets','Подвески|Pendants','Броши|Brooches']
    sizes=[['16','16.5','17','17.5','18'],['единый|one size'],['40','45','50','55'],['16','18','20'],['единый|one size'],['единый|one size']]
    variants, product_ids = {}, []
    for pid in range(1,config['products']+1):
        cat=(pid-1)%6;metal = bi('Золото|Gold') if pid%3 else bi('Серебро|Silver')
        stone = None if cat==2 or pid%4==0 else (pid%4)+1
        w.put('products',product_id=pid,article=f'AUR-{pid:05d}',name=bi(f'Украшение Аврора {pid:03d}|Aurora Jewellery {pid:03d}'),
              category=bi(categories[cat]),metal=metal,fineness=585 if pid%3 else 925,
              collection=bi(['Классика|Classics','Северное сияние|Northern Lights','Геометрия|Geometry'][pid%3]),
              supplier_id=1+pid%4,gemstone_id=stone,stone_carat=f'{(pid%7)/10:.3f}' if stone else '0.000',
              description=bi('Синтетическая карточка ювелирного изделия; характеристики указаны в справочнике.|Synthetic jewellery product card; see catalogue for specifications.'))
        product_ids.append(pid)
        for j,size in enumerate(sizes[cat]):
            vid=len(variants)+1;price=(4500+(pid*313)%7500)*100 if pid%3==0 else (22000+(pid*1793)%180000)*100
            price += j*50000;cost=price*(48+pid%12)//100
            variants[vid]={'product':pid,'price':price,'cost':cost}
            w.put('product_variants',variant_id=vid,product_id=pid,sku=f'AUR-{pid:05d}-{j+1}',
                  size=bi(size) if '|' in size else size,weight_g=f'{1.5+(pid%14)*.7+j*.15:.3f}',
                  list_price=money(price),unit_cost=money(cost))
    for cid in range(1,config['customers']+1):
        w.put('customers',customer_id=cid,alias=bi(f'Клиент {cid:05d}|Customer {cid:05d}'),
              loyalty_tier=bi(['Базовый|Basic','Серебряный|Silver','Золотой|Gold'][cid%3]),registered_date=str(start-dt.timedelta(days=30+cid%365)))
    promotions=[];promo_id=0
    for year in range(start.year,end.year+1):
        for month,day,length,pct,name in [(2,1,14,10,'Подарки ко Дню влюбленных|Valentine Gifts'),(3,1,8,15,'Весенние подарки|Spring Gifts'),(11,20,10,20,'Ювелирная неделя|Jewellery Week'),(12,1,31,12,'Новогодняя коллекция|Holiday Collection')]:
            a=dt.date(year,month,day);b=min(a+dt.timedelta(days=length-1),dt.date(year,12,31))
            if b<start or a>end:continue
            promo_id+=1;eligible={p for p in product_ids if (p+promo_id)%3 != 0}
            promotions.append((promo_id,a,b,pct,eligible))
            nm=bi(name);nm={lang:f'{v} {year}' for lang,v in nm.items()}
            w.put('promotions',promotion_id=promo_id,name=nm,start_date=str(a),end_date=str(b),discount_pct=pct,
                  terms=bi('Только модели из состава акции. Скидки не суммируются; применяется наибольшая.|Eligible designs only. Discounts do not stack; the highest discount applies.'))
            for p in sorted(eligible):w.put('promotion_products',promotion_id=promo_id,product_id=p)
    stock = {(loc,vid):rng.randint(0,3) if loc<=n else rng.randint(12,20) for loc in range(1,depot+1) for vid in variants}
    ids=defaultdict(int)
    def next_id(key):ids[key]+=1;return ids[key]
    def move(date,loc,vid,quantity,kind,ref=0):
        stock[loc,vid]+=quantity
        if stock[loc,vid]<0:raise AssertionError('Negative stock')
        w.put('stock_movements',movement_id=next_id('movement'),movement_date=str(date),division_id=loc,
              variant_id=vid,kind=bi(kind),quantity_delta=quantity,reference_id=ref)
    # Opening quantities are ledger movements, not an unrecorded initial balance.
    for (loc,vid),qty in list(stock.items()):
        stock[loc,vid]=0
        if qty:move(start,loc,vid,qty,'Начальное наличие|Opening stock')
    returns_due=defaultdict(list);review_due=defaultdict(list)
    monthly=defaultdict(lambda:[0,0,set()])
    variant_ids=list(variants)
    day=start
    try:
        while day<=end:
            daynumber=(day-start).days
            if daynumber%7==0:
                for vid in variants:
                    if stock[depot,vid]<25:move(day,depot,vid,40-stock[depot,vid],'Поставка|Supplier receipt',next_id('supply'))
                for loc in range(1,n+1):
                    for vid in variants:
                        if stock[loc,vid]<=1 and rng.random()<.7:
                            qty=min(3-stock[loc,vid],stock[depot,vid]);transfer=next_id('transfer')
                            if qty:
                                move(day,depot,vid,-qty,'Перемещение расход|Transfer out',transfer)
                                move(day,loc,vid,qty,'Перемещение приход|Transfer in',transfer)
            for ret in returns_due.pop(day,[]):
                rid=next_id('return')
                w.put('returns',return_id=rid,sale_id=ret['sale_id'],return_date=str(day),division_id=ret['loc'],variant_id=ret['vid'],
                      quantity=ret['qty'],refund_amount=money(ret['revenue']),cost_amount=money(ret['cost']),reason=bi('Синтетический возврат|Synthetic return'))
                move(day,ret['loc'],ret['vid'],ret['qty'],'Возврат|Customer return',rid)
            offline=defaultdict(int)
            factor={1:.65,2:1.3,3:1.5,11:1.2,12:1.9}.get(day.month,1.0)
            factor*=1.35 if day.weekday()>=5 else .9
            active=[p for p in promotions if p[1]<=day<=p[2]]
            for store in range(1,n+1):
                strength=.7 if store==2 else 1.25 if store==1 else 1
                attempts=max(1,int(config['receipts_per_store_day']*factor*strength+rng.randint(-2,2)))
                for _ in range(attempts):
                    online=rng.random()<.23;loc=depot if online and rng.random()<.6 else store
                    cancelled=online and rng.random()<.12
                    selected=rng.sample(variant_ids,rng.choices([1,2,3],[.65,.3,.05])[0])
                    items=[]
                    for vid in selected:
                        if not cancelled and stock[loc,vid]<1:continue
                        v=variants[vid];eligible=[p for p in active if v['product'] in p[4]]
                        promo=max(eligible,key=lambda p:p[3]) if eligible else None
                        discount=(v['price']*promo[3]+50)//100 if promo else 0
                        items.append((vid,v['price']-discount,discount,promo[0] if promo else None))
                    if not items:continue
                    cid=rng.randint(1,config['customers']);timestamp=f'{day} {rng.randint(10,20):02d}:{rng.randint(0,59):02d}:{rng.randint(0,59):02d}'
                    order_id=next_id('order') if online else None
                    if online:
                        w.put('online_orders',order_id=order_id,created_at=timestamp,customer_id=cid,division_id=loc,
                              status=bi('Отменен|Cancelled') if cancelled else bi('Выполнен|Completed'),
                              delivery_method=bi('Доставка|Delivery') if loc==depot else bi('Самовывоз|Pickup'),order_amount=money(sum(i[1] for i in items)))
                        for vid,net,_,_ in items:w.put('online_order_items',order_line_id=next_id('order_line'),order_id=order_id,variant_id=vid,quantity=1,line_amount=money(net))
                    if cancelled:continue
                    receipt=next_id('receipt');eid=rng.choice(employees[loc])
                    w.put('receipts',receipt_id=receipt,sold_at=timestamp,division_id=loc,employee_id=eid,customer_id=cid,
                          channel=bi('Онлайн|Online') if online else bi('Магазин|Store'),order_id=order_id)
                    if not online:offline[store]+=1
                    bucket=monthly[day.replace(day=1),loc];bucket[1]+=1;bucket[2].add(day)
                    for vid,net,disc,promo in items:
                        sid=next_id('sale');v=variants[vid]
                        w.put('sales',sale_id=sid,receipt_id=receipt,sale_date=str(day),division_id=loc,employee_id=eid,variant_id=vid,
                              promotion_id=promo,quantity=1,unit_price=money(v['price']),discount_amount=money(disc),revenue=money(net),cost_amount=money(v['cost']))
                        move(day,loc,vid,-1,'Продажа|Sale',sid);bucket[0]+=net
                        due=day+dt.timedelta(days=rng.randint(1,14))
                        if rng.random()<.025:returns_due[due].append(dict(sale_id=sid,loc=loc,vid=vid,qty=1,revenue=net,cost=v['cost']))
                    if rng.random()<.12:
                        due=day+dt.timedelta(days=rng.randint(0,5))
                        review_due[due].append((receipt,loc,cid))
            for receipt,loc,cid in review_due.pop(day,[]):
                bad=rng.random()<(.55 if loc==2 else .16)
                topic=bi('Обслуживание|Service') if bad else bi('Качество изделия|Product quality')
                text=bi('Долго ждали консультанта. Хотелось бы более внимательного обслуживания.|We waited a long time for a consultant. More attentive service would help.') if bad else bi('Украшение понравилось, размер подошел. Консультант помог с выбором.|I liked the jewellery and the size fitted. The consultant helped me choose.')
                w.put('customer_reviews',review_id=next_id('review'),receipt_id=receipt,review_date=str(day),division_id=loc,customer_id=cid,
                      rating=rng.choice([1,2,3]) if bad else rng.choice([4,5]),topic=topic,text=text)
            for loc in range(1,n+1):
                w.put('store_traffic',visit_date=str(day),division_id=loc,visitors=max(offline[loc],int(offline[loc]/rng.uniform(.08,.18))+rng.randint(5,20)))
            for (loc,vid),qty in stock.items():
                w.put('inventory',snapshot_date=str(day),division_id=loc,variant_id=vid,on_hand=qty,reserved=0,available=qty)
            if daynumber%100==0:print(f'Synthetic ledger: {day}, {w.counts["sales"]} sale lines, {w.counts["inventory"]} stock snapshots',flush=True)
            day+=dt.timedelta(days=1)
        for (month,loc),(revenue,receipts,dates) in sorted(monthly.items()):
            observed=(min(end,month.replace(day=calendar.monthrange(month.year,month.month)[1]))-max(start,month)).days+1
            scale=calendar.monthrange(month.year,month.month)[1]/observed
            target_factor=.9 if loc==1 else 1.18 if loc==2 else 1+(loc%5-2)*.04
            w.put('sales_plans',month=str(month),division_id=loc,revenue_target=money(int(revenue*scale*target_factor)),receipt_target=max(1,int(receipts*scale*target_factor)))
    finally:
        w.close()
    manifest={'schema_version':1,'config':config,'row_counts':{t.key:w.counts[t.key] for t in TABLES},'files':{},
              'facts':'synthetic; matched RU/EN IDs and numeric values; monetary values RUB',
              'limitations':['same-day finalised orders; end-of-day reservations are zero',
                             'no serialized item IDs, tax accounting or SCD employee history',
                             'monthly targets calibrated from synthetic actuals; not an independent forecast',
                             'returns are simulated events, not a legal return policy']}
    for lang in ('ru','en'):
        for t in TABLES:
            path=Path(output)/lang/f'{t.key}.jsonl.gz'
            manifest['files'][f'{lang}/{t.key}']=hashlib.sha256(path.read_bytes()).hexdigest()
    (Path(output)/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    return manifest
