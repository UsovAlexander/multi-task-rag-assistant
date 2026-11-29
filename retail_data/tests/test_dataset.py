import datetime as dt
import gzip
import json
import sys
import tempfile
import unittest
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from generate import build,calendar
from schema import TABLES

class CompactRussianDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.output=Path(cls.temp.name)/'dataset'
        cfg=json.loads((Path(__file__).resolve().parents[1]/'config.json').read_text())
        cfg.update(start_date='2024-02-01',end_date='2024-02-08',articles=10,assortment_articles_per_store=5)
        cls.manifest=build(cfg,cls.output,render_docs=False)
        cls.rows={}
        for t,(_,cols) in TABLES.items():
            with gzip.open(cls.output/(t+'.jsonl.gz'),'rt') as f:
                cls.rows[t]=[dict(zip([c[0] for c in cols],json.loads(line))) for line in f]
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_keys_and_hierarchy(self):
        for t,(keys,_) in TABLES.items():
            vals=[tuple(r[k] for k in keys) for r in self.rows[t]]
            self.assertEqual(len(vals),len(set(vals)),t)
        nodes={r['КБК']:r for r in self.rows['спр_Подразделения']}
        self.assertGreaterEqual(sum(r['Вид подразделения']=='Магазин' for r in nodes.values()),100)
        self.assertGreaterEqual(len(self.rows['спр_Сотрудники']),1000)
        for n in nodes.values():
            seen=set();current=n
            while current['Родитель КБК'] is not None:
                self.assertNotIn(current['КБК'],seen);seen.add(current['КБК'])
                current=nodes[current['Родитель КБК']]
            self.assertEqual(current['КБК'],'COMP')
    def test_catalog_and_store_coverage(self):
        products=self.rows['спр_Товары']
        self.assertEqual(len({r['Артикул'] for r in products}),10)
        self.assertEqual(len(products),18)
        store_skus={r['Код товара'] for r in self.rows['Остатки_исторические'] if r['КБК']!='WH-001'}
        self.assertEqual(store_skus,{r['Код товара'] for r in products})
        for r in products:
            suffix='БР' if r['Размер'] is None else str(int(Decimal(r['Размер'])))
            self.assertEqual(r['Код товара'],r['Артикул']+'-'+suffix)
    def test_sales_returns_and_employment(self):
        sales=self.rows['Продажи_full'];by_id={s['ID строки']:s for s in sales}
        employees={e['ID Сотрудника']:e for e in self.rows['спр_Сотрудники']}
        self.assertTrue(any(s['Тип операции']=='Возврат' for s in sales))
        for s in sales:
            self.assertEqual(Decimal(s['Выручка']),s['Количество']*Decimal(s['Цена без скидки'])-Decimal(s['Скидка в руб.']))
            e=employees[s['ID продавца']]
            self.assertEqual(e['Код Подразделения'],s['КБК'])
            self.assertLessEqual(e['Дата Приема'],s['Дата'])
            if e['Дата Увольнения']:self.assertLessEqual(s['Дата'],e['Дата Увольнения'])
            if s['Тип операции']=='Возврат':
                original=by_id[s['ID исходной строки']]
                self.assertLess(original['Дата'],s['Дата'])
                self.assertEqual(Decimal(s['Выручка']),-Decimal(original['Выручка']))
    def test_stock_flows_and_reservations(self):
        previous={};totals=defaultdict(lambda:[0,0]);physical=defaultdict(lambda:[0,0])
        for s in self.rows['Продажи_full']:
            physical[(s['Дата'],s['КБК'],s['Код товара'])][0 if s['Количество']>0 else 1]+=abs(s['Количество'])
        for r in self.rows['Остатки_исторические']:
            key=(r['КБК'],r['Код товара'])
            self.assertEqual(r['Остаток на начало'],previous.get(key,r['Остаток на начало']))
            self.assertEqual(r['Остаток'],r['Остаток на начало']+r['Поступление']+r['Перемещение приход']-r['Перемещение расход']-r['Продано']+r['Возвращено'])
            self.assertGreaterEqual(r['Доступно'],0)
            self.assertEqual(r['Доступно'],r['Остаток']-r['Резерв'])
            self.assertEqual([r['Продано'],r['Возвращено']],physical[(r['Дата'],*key)])
            totals[(r['Дата'],r['Код товара'])][0]+=r['Перемещение приход']
            totals[(r['Дата'],r['Код товара'])][1]+=r['Перемещение расход']
            previous[key]=r['Остаток']
        self.assertTrue(all(a==b for a,b in totals.values()))
        for r in self.rows['Остатки_исторические']:
            reserved=sum(o['Количество'] for o in self.rows['Онлайн заказы'] if o['КБК']==r['КБК'] and o['Код товара']==r['Код товара'] and o['Дата создания']<=r['Дата'] and (o['Дата завершения'] is None or o['Дата завершения']>r['Дата']))
            self.assertEqual(reserved,r['Резерв'])
    def test_orders_reconcile_with_sales(self):
        actual=defaultdict(lambda:[0,Decimal(0)])
        for s in self.rows['Продажи_full']:
            if s['Канал']=='Онлайн' and s['Тип операции']=='Продажа':
                val=actual[(s['Номер ОЗ'],s['Код товара'])];val[0]+=s['Количество'];val[1]+=Decimal(s['Выручка'])
        for o in self.rows['Онлайн заказы']:
            key=(o['Номер ОЗ'],o['Код товара'])
            if o['Статус']=='Выдан':self.assertEqual(actual[key],[o['Количество'],Decimal(o['Сумма позиции'])])
            else:self.assertNotIn(key,actual)
    def test_seasonality(self):
        self.assertGreater(calendar(dt.date(2025,3,8))[0],calendar(dt.date(2025,4,12))[0])
        self.assertGreater(calendar(dt.date(2025,12,27))[0],calendar(dt.date(2025,4,12))[0])
