"""Генератор RU v2. Корпоративные строки и реквизиты не используются."""
import argparse
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import platform
from decimal import Decimal
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np
from schema import TABLES, ddl

BASE=Path(__file__).resolve().parent

def money(cents):
    return f'{int(cents)//100}.{int(cents)%100:02d}' if cents>=0 else '-'+money(-cents)

def calendar(day):
    """Сценарная сезонность, не оценка распределения корпоративной компании."""
    months=[.79,.88,1.13,.84,.86,.89,.91,.96,.94,1.02,1.16,1.65]
    weekdays=[.82,.85,.91,.98,1.12,1.28,1.17]
    factor=months[day.month-1]*weekdays[day.weekday()]
    campaign=None
    for month,date,width,amplitude,label in [
        (2,14,5,.55,'Неделя признаний'),(2,23,4,.30,'Подарки февраля'),
        (3,8,6,1.30,'Весенняя искра'),(5,1,3,.12,'Майский свет'),
        (5,9,3,.10,'Майская коллекция'),(6,12,3,.12,'Летний свет'),
        (11,11,3,.35,'Ноябрьские огни'),(12,28,10,.85,'Новогоднее сияние')]:
        delta=(day-dt.date(day.year,month,date)).days
        uplift=amplitude*math.exp(-.5*(delta/width)**2)
        factor*=1+uplift
        if abs(delta)<=width:campaign=label
    # Последняя пятница ноября и следующие выходные.
    black=dt.date(day.year,11,30)
    black-=dt.timedelta(days=(black.weekday()-4)%7)
    if -3<=(day-black).days<=2:
        factor*=1.55;campaign='Большая ноябрьская распродажа'
    if day.month==1 and day.day<=3:factor*=.48
    return factor,campaign

class Writer:
    def __init__(self,path):
        path.mkdir(parents=True,exist_ok=False)
        self.path=path;self.counts=defaultdict(int)
        self.files={t:io.TextIOWrapper(gzip.GzipFile(filename=str(path/(t+'.jsonl.gz')),mode='wb',compresslevel=1,mtime=0),encoding='utf8') for t in TABLES}
    def row(self,table,values):
        if len(values)!=len(TABLES[table][1]):raise AssertionError(table)
        self.files[table].write(json.dumps(values,ensure_ascii=False,separators=(',',':'))+'\n')
        self.counts[table]+=1
    def close(self):
        for f in self.files.values():f.close()

def build(config,output,render_docs=True):
    if config['stores']<100 or config['employees_per_store']<10:raise ValueError('Нужно >=100 магазинов и >=10 сотрудников на магазин')
    start=dt.date.fromisoformat(config['start_date']);end=dt.date.fromisoformat(config['end_date'])
    if end<start or end>dt.date.today():raise ValueError('Некорректный период')
    rng=np.random.default_rng(config['seed']);w=Writer(output)
    nodes=[];node_by_id={};employees=[];staff=defaultdict(list)
    roots=['Лазур','Янтар','Искр','Светл','Рос','Зор','Ветр','Луч','Мир','Снеж','Злат','Серебр']
    def person(i):
        # ФИО не берутся из кадровой системы; комбинации строятся независимо.
        male_names=['Алексей','Михаил','Илья','Даниил','Роман','Павел','Виктор','Олег','Никита','Антон']
        female_names=['Анна','Мария','Елена','Ольга','Ирина','Наталья','Вера','Алина','Дарья','Светлана']
        male_fathers=['Андреевич','Викторович','Игоревич','Павлович','Олегович','Романович','Сергеевич','Данилович','Алексеевич','Михайлович','Ильич','Евгеньевич','Никитич']
        female_fathers=['Андреевна','Викторовна','Игоревна','Павловна','Олеговна','Романовна','Сергеевна','Даниловна','Алексеевна','Михайловна','Ильинична','Евгеньевна','Никитична']
        surnames=[a+b for a in roots for b in ['озеров','огорский','олесов','оградов','оцветов','опольский','олучев','одольский','оветров','обережный','окаменев','оладов']]
        k=i-1;female=k%3!=0
        surname=surnames[k%len(surnames)]
        if female:
            surname=surname[:-2]+'ая' if surname.endswith(('ий','ый')) else surname+'а'
        names=female_names if female else male_names
        fathers=female_fathers if female else male_fathers
        return f'{surname} {names[(k//len(surnames))%len(names)]} {fathers[(k//(len(surnames)*len(names)))%len(fathers)]}'
    def employee(node,role,boss=None,hire=None,termination=None,part=False):
        eid=f'EMP-{len(employees)+1:05d}'
        row=[eid,person(len(employees)+1),node,boss,role,'Неполная' if part else 'Полная','0.50' if part else '1.00',str(hire or start-dt.timedelta(days=400)),str(termination) if termination else None]
        employees.append(row);staff[node].append(row);return eid
    def node(code,name,parent,kind,territory=None,branch=None,city=None,format=None,area=0,opened=None):
        parent_boss=node_by_id[parent][-1] if parent else None
        manager=employee(code,{'Компания':'Генеральный директор','Территория':'Директор территории','Филиал':'Директор филиала','Магазин':'Директор магазина','Склад':'Начальник склада','Офис':'Руководитель службы'}[kind],parent_boss,opened)
        row=[code,name,parent,kind,territory,(node_by_id[territory][1] if territory in node_by_id else name) if territory else None,branch,(node_by_id[branch][1] if branch in node_by_id else name) if branch else None,city,format,money(area),str(opened or start-dt.timedelta(days=700)),None,manager]
        nodes.append(row);node_by_id[code]=row;return row
    node('COMP','Ювелирная сеть «Люменора» — вымышленная компания',None,'Компания',opened=start-dt.timedelta(days=4000))
    for t in range(4):
        tid=f'TD-{t+1:02d}';node(tid,f'Вымышленная территория {roots[t]}ия','COMP','Территория',tid,opened=start-dt.timedelta(days=3500))
        for b in range(3):
            bid=f'BR-{t*3+b+1:02d}';node(bid,f'Вымышленный филиал {roots[t*3+b]}ория',tid,'Филиал',tid,bid,opened=start-dt.timedelta(days=3000))
    shops=[]
    for i in range(config['stores']):
        bid=f'BR-{i%12+1:02d}';tid=f'TD-{(i%12)//3+1:02d}'
        opened=start-dt.timedelta(days=365+int(rng.integers(0,1200))) if i<90 else start+dt.timedelta(days=(i-89)*24)
        shop=node(f'SH-{i+1:03d}',f'Салон «{roots[i%12]}ория-{i+1:03d}»',bid,'Магазин',tid,bid,f'Вымышленный город {roots[(i//3)%12]}олесье-{i//3+1:02d}',str(rng.choice(['ТЦ','Улица','Флагман'],p=[.58,.32,.10])),int(rng.integers(3500,19000)),opened)
        shops.append(shop)
        for j in range(config['employees_per_store']-1):
            termination=dt.date(2026,5,15) if j==10 and i%4==0 else None
            employee(shop[0],'Старший продавец' if j==0 else 'Продавец-консультант',shop[-1],max(opened,start-dt.timedelta(days=int(rng.integers(1,700)))),termination,j>=9)
    node('WH-001','Центральный склад «Светохранилище»','COMP','Склад')
    for office in ['Аналитика','Финансы','Кадровая служба']:
        o=node(f'OF-{len(nodes):03d}','Служба «'+office+'»','COMP','Офис')
        for j in range(4):employee(o[0],'Специалист',o[-1])
    products={};article_skus=[]
    groups=['Кольца','Серьги','Цепи','Браслеты','Подвески']
    for i in range(config['articles']):
        group=groups[i%5];gold=bool(rng.random()<.64)
        stone=str(rng.choice(['Без вставки','Фианит','Бриллиант','Жемчуг'],p=[.38,.40,.14,.08]))
        if not gold and stone=='Бриллиант':stone='Фианит'
        weight=round(float(rng.lognormal(1.0,.48)),3)
        base=int(round(float(rng.lognormal(math.log(23000 if gold else 3800),.48))/10))*1000
        if stone=='Бриллиант':base*=2
        cost=int(base*float(rng.uniform(.32,.54)))
        article=f'LM-{i+1:04d}';sizes=[16.,17.,18.] if group=='Кольца' else [45.,50.] if group=='Цепи' else [17.,19.] if group=='Браслеты' else [None]
        skus=[]
        for size in sizes:
            sku=article+('-БР' if size is None else '-'+str(int(size)))
            scale=1 if size is None else 1+(size-sizes[0])*.012
            p=int(round(base*scale));c=int(round(cost*scale))
            row=[sku,article,None if size is None else f'{size:.2f}',f'{group} «{roots[i%12]}овый свет» {sku}','Украшения',group,'Золото' if gold else 'Серебро',str(rng.choice(['Желтый','Белый','Красный'])) if gold else 'Белый',585 if gold else 925,stone,f'Коллекция «{roots[(i//5)%12]}ея»',f'{weight*scale:.3f}',money(p),money(c)]
            products[sku]={'row':row,'price':p,'cost':c};skus.append(sku)
            w.row('спр_Товары',row)
        article_skus.append(skus)
    for row in nodes:w.row('спр_Подразделения',row)
    for row in employees:w.row('спр_Сотрудники',row)
    assortments={};scales={};conversions={};targets={}
    coverage=rng.permutation(len(article_skus)) if config.get('cover_catalog') else None
    per_shop=math.ceil(len(article_skus)/len(shops))
    if config.get('cover_catalog') and config['assortment_articles_per_store']<per_shop:
        raise ValueError('Ассортимент магазинов недостаточен для покрытия каталога')
    for shop_index,shop in enumerate(shops):
        code=shop[0]
        size=min(config['assortment_articles_per_store'],len(article_skus))
        if coverage is None:
            ix=rng.choice(len(article_skus),size=size,replace=False)
        else:
            mandatory=coverage[shop_index*per_shop:(shop_index+1)*per_shop]
            candidates=np.setdiff1d(np.arange(len(article_skus)),mandatory)
            extra=rng.choice(candidates,size=size-len(mandatory),replace=False)
            ix=np.concatenate((mandatory,extra))
        assortments[code]=[sku for j in sorted(ix) for sku in article_skus[j]]
        scales[code]=float(rng.lognormal(0,.36))*(float(shop[10])/90)**.22
        conversions[code]=float(rng.beta(18,120))
        targets[code]=float(rng.uniform(.92,1.13))
    stock={('WH-001',sku):int(rng.integers(config.get('warehouse_initial_min',400),config.get('warehouse_initial_max',700))) for sku in products}
    reserves=defaultdict(int);events=defaultdict(list);returns=defaultdict(list)
    line_id=0;receipt_id=0;order_id=0
    for di in range((end-start).days+1):
        day=start+dt.timedelta(days=di);date=str(day);season,campaign=calendar(day)
        trend=1+di/365*.045
        price_factor=1+di/365*.055
        flow=defaultdict(lambda:[0,0,0,0,0]) # external, transfer in, transfer out, sold, returned
        opening=dict(stock)
        def ensure(code,sku,need):
            key=(code,sku);free=stock.get(key,0)-reserves[key]
            if free>=need:return
            qty=max(need-free,int(rng.integers(4,12)))
            warehouse=('WH-001',sku)
            if stock[warehouse]<qty:
                supply=qty-stock[warehouse]+int(rng.integers(200,500))
                stock[warehouse]+=supply;flow[warehouse][0]+=supply
            stock[warehouse]-=qty;flow[warehouse][2]+=qty
            stock[key]=stock.get(key,0)+qty;flow[key][1]+=qty
        def seller(code):
            active=[e[0] for e in staff[code] if e[7]<=date and (e[8] is None or date<=e[8])]
            return str(rng.choice(active))
        def sale(code,items,channel,hour,order=None,receipt=None):
            nonlocal line_id,receipt_id
            if receipt is None:
                receipt_id+=1;receipt=f'CHK-{receipt_id:010d}'
            operation=int(receipt.rsplit('-',1)[1])
            emp=seller(code);payment=str(rng.choice(['Карта','СБП','Наличные','Рассрочка'],p=[.53,.29,.14,.04]))
            for position,item in enumerate(items,1):
                sku,qty,price,discount=item
                ensure(code,sku,qty)
                key=(code,sku);stock[key]-=qty;flow[key][3]+=qty
                line_id+=1
                row=[date,f'{date} {hour:02d}:{int(rng.integers(0,60)):02d}:00',code,line_id,operation,receipt,position,emp,sku,qty,money(price),money(discount),money(qty*price-discount),money(qty*products[sku]['cost']),channel,'Продажа',order,None,payment,campaign]
                w.row('Продажи_full',row)
                if rng.random()<.027:
                    rd=day+dt.timedelta(days=int(rng.integers(1,22)))
                    if rd<=end:returns[rd].append(row)
            return receipt
        # Возвраты прошлых дней: полная строка, максимум один возврат на строку.
        for original in returns.pop(day,[]):
            code,sku=original[2],original[8];qty=original[9]
            stock[(code,sku)]+=qty;flow[(code,sku)][4]+=qty
            line_id+=1;receipt_id+=1
            row=list(original);row[:8]=[date,f'{date} 12:00:00',code,line_id,receipt_id,f'RET-{receipt_id:010d}',1,seller(code)]
            row[9]=-qty
            for idx in [11,12,13]:row[idx]=money(-int(Decimal(original[idx])*100))
            row[15]='Возврат';row[17]=original[3]
            w.row('Продажи_full',row)
        # Заказы прошлых дней выдают или отменяют с освобождением резерва.
        def complete(event):
            code,number,items,status,check=event
            for sku,qty,price,discount in items:reserves[(code,sku)]-=qty
            if status=='Выдан':sale(code,items,'Онлайн',int(rng.integers(10,22)),number,check)
        for event in events.pop(day,[]):complete(event)
        for shop in shops:
            code=shop[0]
            if date<shop[11]:continue
            if (code,assortments[code][0]) not in stock:
                for sku in assortments[code]:ensure(code,sku,int(rng.integers(3,10)))
            mean_visits=88*scales[code]*season*trend
            conversion=conversions[code]
            # План строится от ожидания, независимо от фактических случайных счетчиков.
            expected_checks=mean_visits*conversion
            avg_price=sum(products[s]['price'] for s in assortments[code])/len(assortments[code])*price_factor*.86
            plan_revenue=expected_checks*1.24*avg_price*.973*targets[code]
            w.row('Планы',[date,code,money(round(plan_revenue)),money(round(plan_revenue*.23)),round(mean_visits*targets[code]),round(expected_checks*targets[code]),round(expected_checks*1.24*targets[code])])
            # Gamma–Poisson mixture (negative binomial) + multinomial часовой профиль.
            total=int(rng.negative_binomial(22,22/(22+mean_visits)))
            hourly=rng.multinomial(total,np.array([.045,.065,.075,.08,.08,.075,.08,.10,.12,.115,.10,.065]))
            def basket():
                count=int(rng.choice([1,2,3],p=[.79,.19,.02]))
                chosen=rng.choice(assortments[code],size=count,replace=False)
                result=[]
                for sku in chosen:
                    qty=2 if rng.random()<.025 else 1
                    price=round(products[sku]['price']*price_factor)
                    rate=float(rng.beta(2.0,10.0))+(0.07 if campaign else 0)
                    discount=round(qty*price*min(rate,.60))
                    result.append((str(sku),qty,price,discount))
                return result
            for offset,visitors in enumerate(hourly):
                hour=offset+10;visitors=int(visitors)
                w.row('Трафик',[date,code,hour,visitors])
                for _ in range(int(rng.binomial(visitors,conversion))):sale(code,basket(),'Розница',hour)
            for _ in range(int(rng.poisson(expected_checks*.23))):
                order_id+=1;number=f'WEB-{order_id:010d}'
                items=basket();cancelled=bool(rng.random()<.15)
                delay=int(rng.choice([0,1,2,3,5],p=[.28,.30,.23,.14,.05]));due=day+dt.timedelta(days=delay)
                status='В обработке' if due>end else 'Отменен' if cancelled else 'Выдан'
                check=None
                if status=='Выдан':receipt_id+=1;check=f'CHK-{receipt_id:010d}'
                delivery=str(rng.choice(['Самовывоз','Курьер'],p=[.73,.27]));source=str(rng.choice(['Сайт','Приложение'],p=[.55,.45]))
                for pos,(sku,qty,price,discount) in enumerate(items,1):
                    ensure(code,sku,qty);reserves[(code,sku)]+=qty
                    w.row('Онлайн заказы',[date,number,pos,code,sku,qty,money(qty*price-discount),status,str(due) if due<=end else None,check,delivery,source])
                event=(code,number,items,status,check)
                if due==day:complete(event)
                elif due<=end:events[due].append(event)
        for key,balance in stock.items():
            code,sku=key;external,tin,tout,sold,returned=flow[key];begin=opening.get(key,0)
            if balance!=begin+external+tin-tout-sold+returned:raise AssertionError('Нарушен баланс')
            if not 0<=reserves[key]<=balance:raise AssertionError('Некорректный резерв')
            w.row('Остатки_исторические',[date,code,sku,begin,external,tin,tout,sold,returned,balance,reserves[key],balance-reserves[key],money(balance*products[sku]['cost'])])
        if di%90==0:print(f'{date}: продажи {w.counts["Продажи_full"]:,}',flush=True)
    w.close()
    manifest={'schema_version':2,'language':'ru','config':config,'row_counts':dict(w.counts),'python':platform.python_version(),'numpy':np.__version__,'bit_generator':'PCG64','files':{t:hashlib.sha256((output/(t+'.jsonl.gz')).read_bytes()).hexdigest() for t in TABLES},'source_rows_used':0,'limitations':['Структура корпоративных остатков и заказов недоступна по правам; эти две таблицы спроектированы по требованиям.','Сезонность и параметры — сценарная модель, не статистическая оценка компании.','Постоянное назначение сотрудников без кадровой истории переводов.','Все магазины используют Europe/Moscow.','Физический товар не имеет поштучных УИН; остатки на размерный SKU.']}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    if render_docs:render(output,manifest)
    return manifest

def render(output,manifest):
    folder=BASE/'sql';folder.mkdir(exist_ok=True)
    (folder/'ru.sql').write_text('-- Synthetic retail database schema.\n'+';\n\n'.join(ddl(t) for t in TABLES)+';\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=BASE/'config.json')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();build(json.loads(args.config.read_text()),args.output)
