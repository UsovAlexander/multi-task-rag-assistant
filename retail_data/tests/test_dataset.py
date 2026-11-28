import collections
import contextlib
import datetime as dt
from decimal import Decimal
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from generate import build, localize
from schema import TABLES, SCHEMA, ddl
from hr import parts, translated_value
from run import prepare_increment


class DatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        config=json.loads((Path(__file__).resolve().parents[1]/'config.json').read_text())
        config.update(start_date='2026-10-01',end_date='2026-11-28',stores=2,products=12,customers=20,receipts_per_store_day=8)
        with contextlib.redirect_stdout(io.StringIO()):
            cls.manifest=build(config,cls.root)
        cls.rows={}
        for lang in ('ru','en'):
            cls.rows[lang]={}
            for t in TABLES:
                with gzip.open(cls.root/lang/f'{t.key}.jsonl.gz','rt') as f:
                    cls.rows[lang][t.key]=[{c.key:row[c.name(lang)] for c in t.columns} for row in map(json.loads,f)]

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_bilingual_numeric_and_key_identity(self):
        for t in TABLES:
            self.assertEqual(len(self.rows['ru'][t.key]),len(self.rows['en'][t.key]))
            for ru,en in zip(self.rows['ru'][t.key],self.rows['en'][t.key]):
                for c in t.columns:
                    if c.type not in ('String','LowCardinality(String)'):
                        self.assertEqual(ru[c.key],en[c.key],(t.key,c.key))
        self.assertNotEqual(self.rows['ru']['products'][0]['name'],self.rows['en']['products'][0]['name'])

    def test_all_keys_and_references(self):
        rows=self.rows['en']
        for t in TABLES:
            keys=[tuple(r[k] for k in t.order) for r in rows[t.key]]
            self.assertEqual(len(keys),len(set(keys)),t.key)
            for c in t.columns:
                if c.ref:
                    target,key=c.ref.split('.');allowed={r[key] for r in rows[target]}
                    self.assertTrue(all(r[c.key] is None or r[c.key] in allowed for r in rows[t.key]),(t.key,c.key))

    def test_daily_inventory_and_transfer_balance(self):
        rows=self.rows['en'];deltas=collections.defaultdict(int)
        transfers=collections.defaultdict(int)
        for m in rows['stock_movements']:
            deltas[m['movement_date'],m['division_id'],m['variant_id']]+=m['quantity_delta']
            if m['kind'].startswith('Transfer'):
                transfers[m['reference_id']]+=m['quantity_delta']
        self.assertTrue(transfers)
        self.assertEqual(set(transfers.values()),{0})
        state=collections.defaultdict(int)
        for r in rows['inventory']:
            key=r['division_id'],r['variant_id']
            state[key]+=deltas[r['snapshot_date'],*key]
            self.assertEqual(r['on_hand'],state[key])
            self.assertGreaterEqual(r['on_hand'],0)
            self.assertEqual(r['available'],r['on_hand']-r['reserved'])
        self.assertEqual(len(rows['inventory']),59*3*len(rows['product_variants']))

    def test_order_receipt_sale_reconciliation(self):
        rows=self.rows['en'];receipts={r['order_id']:r for r in rows['receipts'] if r['order_id'] is not None}
        totals=collections.defaultdict(Decimal)
        for x in rows['online_order_items']:totals[x['order_id']]+=Decimal(x['line_amount'])
        self.assertTrue(any(o['status']=='Cancelled' for o in rows['online_orders']))
        for order in rows['online_orders']:
            self.assertEqual(Decimal(order['order_amount']),totals[order['order_id']])
            self.assertEqual(order['order_id'] in receipts,order['status']=='Completed')
        divisions={r['employee_id']:r['division_id'] for r in rows['employees']}
        receipt_map={r['receipt_id']:r for r in rows['receipts']}
        for s in rows['sales']:
            self.assertEqual(Decimal(s['revenue']),Decimal(s['unit_price'])*s['quantity']-Decimal(s['discount_amount']))
            self.assertEqual(s['division_id'],divisions[s['employee_id']])
            self.assertEqual(s['division_id'],receipt_map[s['receipt_id']]['division_id'])

    def test_returns_and_promotion_eligibility(self):
        rows=self.rows['en'];sales={r['sale_id']:r for r in rows['sales']}
        variants={r['variant_id']:r['product_id'] for r in rows['product_variants']}
        promos={r['promotion_id']:r for r in rows['promotions']}
        eligible={(r['promotion_id'],r['product_id']) for r in rows['promotion_products']}
        self.assertTrue(rows['returns'])
        for r in rows['returns']:
            s=sales[r['sale_id']]
            self.assertGreaterEqual(r['return_date'],s['sale_date'])
            self.assertEqual(r['refund_amount'],s['revenue'])
        for s in rows['sales']:
            if s['promotion_id'] is not None:
                p=promos[s['promotion_id']]
                self.assertLessEqual(p['start_date'],s['sale_date'])
                self.assertGreaterEqual(p['end_date'],s['sale_date'])
                self.assertIn((s['promotion_id'],variants[s['variant_id']]),eligible)

    def test_ddl_has_every_localized_comment(self):
        for lang in ('ru','en'):
            for t in TABLES:
                sql=ddl(t,'retail_data_'+lang,lang)
                self.assertEqual(sql.count(' COMMENT '),len(t.columns))
                self.assertIn(t.name(lang),sql)

    def test_append_keeps_existing_facts_and_monthly_targets(self):
        previous=self.root/'previous';candidate=self.root/'candidate'
        config=dict(self.manifest['config'],start_date='2026-10-01',end_date='2026-10-14')
        with contextlib.redirect_stdout(io.StringIO()):
            build(config,previous)
            build(dict(config,end_date='2026-10-31'),candidate)
        additions=prepare_increment(previous,candidate)
        self.assertGreater(additions['en/sales'],0)
        self.assertEqual(additions['en/products'],0)
        self.assertEqual(additions['en/sales_plans'],0)
        self.assertEqual(additions['en/inventory'],17*3*len(self.rows['en']['product_variants']))


class TranslationTest(unittest.TestCase):
    def test_keep_html_numbers_urls_and_nulls(self):
        text='<p>Зарплата 100000 RUB. Сайт https://example.org/test</p>'
        cache={seg.strip():'Salary' if 'Зарплата' in seg else ' Website' for seg,needed in parts(text) if needed}
        value=translated_value(text,cache)
        self.assertIn('<p>',value);self.assertIn('</p>',value)
        self.assertIn('100000',value);self.assertIn('https://example.org/test',value)
        self.assertIsNone(translated_value(None,cache))
        self.assertEqual(translated_value(['SQL',None],cache),['SQL',None])

    def test_long_text_is_not_truncated(self):
        text='Работа в магазине. '*200
        self.assertEqual(''.join(x for x,_ in parts(text)),text)
        self.assertTrue(all(len(x)<=400 for x,needed in parts(text) if needed))

    def test_angle_bracket_prose_is_translated_not_treated_as_html(self):
        prose='<Ювелирный магазин>'
        self.assertTrue(any(needed for segment,needed in parts(prose)))
        tag='<a href="https://example.org/русский">'
        self.assertEqual(list(parts(tag)),[(tag,False)])


if __name__=='__main__':unittest.main()
