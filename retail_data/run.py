"""Standalone CLI for building, loading, extending and packaging a bilingual dataset."""
import argparse
import gzip
import hashlib
import json
import tarfile
import datetime as dt
from pathlib import Path

from ch import ClickHouse, assert_target, qi
from generate import BASE, build
from schema import TABLES, SCHEMA, ddl


def load(ch, output, config):
    manifest = json.loads((output/'manifest.json').read_text())
    if manifest.get('schema_version')!=1:raise ValueError('Unsupported dataset schema version')
    if manifest['config'] != config:
        raise ValueError('Configuration does not match the generated dataset')
    for lang,db in config['databases'].items():
        assert_target(db)
        ch.execute(f'CREATE DATABASE IF NOT EXISTS {qi(db)}')
        for t in TABLES:
            path=output/lang/f'{t.key}.jsonl.gz'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['files'][f'{lang}/{t.key}']:
                raise ValueError(f'Checksum mismatch: {lang}/{t.key}')
            ch.execute(ddl(t,db,lang))
            if ch.count(db,t.name(lang)):
                raise ValueError(f'{db}.{t.name(lang)} is not empty; no append/overwrite allowed')
    for lang,db in config['databases'].items():
        for t in TABLES:
            with gzip.open(output/lang/f'{t.key}.jsonl.gz','rb') as f:
                batch=[]
                for line in f:
                    batch.append(line)
                    if len(batch)==20000:
                        ch.execute(f'INSERT INTO {qi(db)}.{qi(t.name(lang))} FORMAT JSONEachRow',b''.join(batch));batch=[]
                if batch:ch.execute(f'INSERT INTO {qi(db)}.{qi(t.name(lang))} FORMAT JSONEachRow',b''.join(batch))
            actual=ch.count(db,t.name(lang))
            if actual!=manifest['row_counts'][t.key]:raise AssertionError(f'Count mismatch {db}.{t.key}')
            print(f'{db}.{t.name(lang)}: {actual}',flush=True)
    (output/'server_state.json').write_text(json.dumps(server_state(ch,config),indent=2))
    set_current(output)


def set_current(output):
    import os
    (BASE/'output').mkdir(exist_ok=True)
    (BASE/'output'/'current.json').write_text(json.dumps({'dataset_path':os.path.relpath(output,BASE)}))


def server_state(ch,config):
    result={}
    for lang,db in config['databases'].items():
        for t in TABLES:
            result[f'{lang}/{t.key}']=ch.rows(f'SELECT count() n,toString(sum(cityHash64(tuple(*)))) h FROM {qi(db)}.{qi(t.name(lang))}')[0]
    return result


def prepare_increment(previous,candidate):
    """Freeze previously published targets and verify every existing row is an exact prefix."""
    manifest=json.loads((candidate/'manifest.json').read_text())
    old_manifest=json.loads((previous/'manifest.json').read_text())
    additions={}
    for lang in ('ru','en'):
        # A published monthly plan remains fixed when extending a partial month.
        t=SCHEMA['sales_plans'];keys=[t.col(k,lang) for k in ('month','division_id')]
        path=candidate/lang/'sales_plans.jsonl.gz'
        with gzip.open(previous/lang/'sales_plans.jsonl.gz','rt') as f:
            fixed={tuple(row[k] for k in keys):row for row in map(json.loads,f)}
        with gzip.open(path,'rt') as f:
            planned=[json.loads(line) for line in f]
        with gzip.open(path,'wt',encoding='utf8') as f:
            for row in list(fixed.values())+[row for row in planned if tuple(row[k] for k in keys) not in fixed]:
                f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
        manifest['files'][f'{lang}/sales_plans']=hashlib.sha256(path.read_bytes()).hexdigest()
        for t in TABLES:
            with gzip.open(previous/lang/f'{t.key}.jsonl.gz','rb') as old,gzip.open(candidate/lang/f'{t.key}.jsonl.gz','rb') as new:
                old_count=0
                for oldline in old:
                    old_count+=1
                    newline=next(new,b'')
                    if json.loads(oldline)!=json.loads(newline):
                        raise ValueError(f'Existing prefix changed at {lang}/{t.key}; append refused')
                if old_count!=old_manifest['row_counts'][t.key]:raise ValueError('Previous manifest row count mismatch')
                additional=sum(1 for _ in new)
            additions[f'{lang}/{t.key}']=additional
    manifest['append_from']=old_manifest['config']['end_date']
    manifest['published_monthly_plans']='frozen from previous dataset'
    (candidate/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    return additions


def append(ch,previous,candidate,end_date,start_date=None,allow_future=False,dry_run=False):
    manifest=json.loads((previous/'manifest.json').read_text());config=manifest['config']
    old_end=dt.date.fromisoformat(config['end_date']);new_end=dt.date.fromisoformat(end_date)
    expected=old_end+dt.timedelta(days=1)
    if new_end<=old_end:raise ValueError('Append must end after the existing period; overlapping ranges refused')
    if start_date and dt.date.fromisoformat(start_date)!=expected:
        raise ValueError(f'Append start must be {expected}; gaps and overlaps refused')
    if not (previous/'server_state.json').exists():raise ValueError('Run validate on the current dataset before append')
    if server_state(ch,config)!=json.loads((previous/'server_state.json').read_text()):
        raise ValueError('Database differs from validated dataset; refusing append')
    extended=dict(config,end_date=end_date)
    if allow_future:extended['allow_future']=True
    build(extended,candidate)
    additions=prepare_increment(previous,candidate)
    report={'start_date':str(expected),'end_date':end_date,'additions':additions,'dry_run':dry_run}
    (candidate/'append_plan.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    if dry_run:return
    for lang,db in extended['databases'].items():
        assert_target(db)
        for t in TABLES:
            with gzip.open(candidate/lang/f'{t.key}.jsonl.gz','rb') as f:
                for _ in range(manifest['row_counts'][t.key]):next(f)
                batch=[]
                for line in f:
                    batch.append(line)
                    if len(batch)==20000:
                        ch.execute(f'INSERT INTO {qi(db)}.{qi(t.name(lang))} FORMAT JSONEachRow',b''.join(batch));batch=[]
                if batch:ch.execute(f'INSERT INTO {qi(db)}.{qi(t.name(lang))} FORMAT JSONEachRow',b''.join(batch))
            journal=candidate/'append_progress.json'
            done=json.loads(journal.read_text()) if journal.exists() else []
            done.append(f'{lang}/{t.key}');journal.write_text(json.dumps(done))
    validate(ch,extended,candidate)
    set_current(candidate)
    from knowledge import render
    render(extended)
    print(f'Append completed. Current full dataset: {candidate}',flush=True)


def validate(ch,config,output):
    results={}
    for lang,db in config['databases'].items():
        def tn(key):return f'{qi(db)}.{qi(SCHEMA[key].name(lang))}'
        def cn(table,key,alias=''):return (alias+'.' if alias else '')+qi(SCHEMA[table].col(key,lang))
        checks={}
        for t in TABLES:
            checks['count_'+t.key]=ch.count(db,t.name(lang))
            # ORDER BY columns constitute the logical key in this dataset.
            keys=','.join(cn(t.key,k) for k in t.order)
            bad=ch.rows(f'SELECT count() n FROM (SELECT {keys},count() c FROM {tn(t.key)} GROUP BY {keys} HAVING c>1)')[0]['n']
            if int(bad):raise AssertionError(f'Duplicate key: {lang}.{t.key}')
            for col in t.columns:
                if not col.ref:continue
                target,field=col.ref.split('.')
                query=(f'SELECT count() n FROM {tn(t.key)} a WHERE {cn(t.key,col.key,"a")} IS NOT NULL AND '
                       f'{cn(t.key,col.key,"a")} NOT IN (SELECT {cn(target,field)} FROM {tn(target)})')
                if int(ch.rows(query)[0]['n']):raise AssertionError(f'Orphan: {lang}.{t.key}.{col.key}')
        def check(label,query):
            n=int(ch.rows(query)[0]['n']);checks[label]=n
            if n:raise AssertionError(f'{lang}: {label}: {n}')
        s=lambda k:cn('sales',k)
        check('sales_arithmetic',f'SELECT count() n FROM {tn("sales")} WHERE {s("revenue")}!={s("quantity")}*{s("unit_price")}-{s("discount_amount")}')
        inv=lambda k:cn('inventory',k)
        check('inventory_nonnegative',f'SELECT count() n FROM {tn("inventory")} WHERE {inv("on_hand")}<0 OR {inv("available")}!={inv("on_hand")}-{inv("reserved")}')
        # Full daily movement reconciliation, including opening stock.
        i=lambda k:cn('inventory',k,'i');m=lambda k:cn('stock_movements',k,'m')
        query=(f'SELECT count() n FROM (SELECT {i("snapshot_date")} d,{i("division_id")} l,{i("variant_id")} v,'
               f'{i("on_hand")} balance,lagInFrame({i("on_hand")},1,0) OVER '
               f'(PARTITION BY {i("division_id")},{i("variant_id")} ORDER BY {i("snapshot_date")} '
               f'ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) previous '
               f'FROM {tn("inventory")} i) s LEFT JOIN '
               f'(SELECT {m("movement_date")} d,{m("division_id")} l,{m("variant_id")} v,sum({m("quantity_delta")}) delta '
               f'FROM {tn("stock_movements")} m GROUP BY d,l,v) m USING(d,l,v) WHERE s.balance-s.previous!=ifNull(m.delta,0)')
        check('inventory_daily_reconciliation',query)
        od=lambda k:cn('online_orders',k,'o');oi=lambda k:cn('online_order_items',k,'x')
        check('order_totals',f'SELECT count() n FROM {tn("online_orders")} o INNER JOIN '
              f'(SELECT {cn("online_order_items","order_id")} id,sum({cn("online_order_items","line_amount")}) total FROM {tn("online_order_items")} GROUP BY id) x '
              f'ON {od("order_id")}=x.id WHERE {od("order_amount")}!=x.total')
        check('cancelled_orders_without_receipts',f'SELECT count() n FROM {tn("online_orders")} o INNER JOIN {tn("receipts")} r '
              f'ON {od("order_id")}={cn("receipts","order_id","r")} WHERE {od("status")}='+ ("'Отменен'" if lang=='ru' else "'Cancelled'"))
        check('returns_date_and_amount',f'SELECT count() n FROM {tn("returns")} r INNER JOIN {tn("sales")} s '
              f'ON {cn("returns","sale_id","r")}={cn("sales","sale_id","s")} WHERE '
              f'{cn("returns","return_date","r")}<{cn("sales","sale_date","s")} OR '
              f'{cn("returns","refund_amount","r")}>{cn("sales","revenue","s")} OR '
              f'{cn("returns","quantity","r")}>{cn("sales","quantity","s")}')
        days=(__import__('datetime').date.fromisoformat(config['end_date'])-__import__('datetime').date.fromisoformat(config['start_date'])).days+1
        expected=(config['stores']+1)*checks['count_product_variants']*days
        if checks['count_inventory']!=expected:raise AssertionError('Daily SKU/location snapshot coverage incomplete')
        checks['expected_inventory_rows']=expected
        checks['revenue_sum']=ch.rows(f'SELECT toString(sum({s("revenue")})) n FROM {tn("sales")}')[0]['n']
        results[lang]=checks
    if results['ru']!=results['en']:raise AssertionError('RU/EN metrics differ')
    results['status']='passed';results['checks']='keys, FKs, amounts, returns, daily stock, language parity'
    (output/'validation.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    (output/'server_state.json').write_text(json.dumps(server_state(ch,config),indent=2))
    print('Validation passed: keys, relations, money, order totals, daily stock and RU/EN parity.',flush=True)
    return results


def bundle(output,destination):
    # Explicit allowlist; no env, model, cache, credentials or arbitrary files.
    required=[output/'manifest.json']
    required += [output/lang/f'{t.key}.jsonl.gz' for lang in ('ru','en') for t in TABLES]
    if not all(p.exists() for p in required):raise ValueError('Build dataset before bundling')
    with tarfile.open(destination,'w:gz') as tar:
        for p in required:tar.add(p,arcname='dataset/'+str(p.relative_to(output)))
        if (output/'validation.json').exists():tar.add(output/'validation.json',arcname='dataset/validation.json')
        for dirname in ('knowledge','sql'):
            for p in sorted((BASE/dirname).rglob('*')):
                if p.is_file():tar.add(p,arcname=dirname+'/'+str(p.relative_to(BASE/dirname)))
        # Actual HR snapshots and translations are private data, explicitly included if complete.
        hr=BASE/'output'/'hr'
        if (hr/'publish_report.json').exists():
            for name in ['source_manifest.json','publish_report.json']+[f'{t}.{lang}.jsonl.gz' for t in ('hh_vacancies','hh_resumes') for lang in ('ru','en')]:
                tar.add(hr/name,arcname='hr/'+name)
    digest=hashlib.sha256(Path(destination).read_bytes()).hexdigest()
    Path(str(destination)+'.sha256').write_text(digest+'  '+Path(destination).name+'\n')
    print(f'Portable bundle created: {destination}',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['build','load','validate','docs','bundle','append'])
    p.add_argument('--profile',choices=['full','smoke'],default='full')
    p.add_argument('--config',type=Path,default=BASE/'config.json')
    p.add_argument('--output',type=Path)
    p.add_argument('--env-file')
    p.add_argument('--start-date',help='Inclusive YYYY-MM-DD; for append must follow the current last day')
    p.add_argument('--end-date',help='Inclusive YYYY-MM-DD')
    p.add_argument('--allow-future',action='store_true',help='Explicitly permit future synthetic events')
    p.add_argument('--next-output',type=Path,help='New complete dataset directory for append')
    p.add_argument('--dry-run',action='store_true',help='Prepare append plan, without inserting data')
    args=p.parse_args();config=json.loads(args.config.read_text())
    if args.profile=='smoke':config.update(start_date='2026-11-01',end_date='2026-11-07',stores=2,products=12,customers=30,receipts_per_store_day=4)
    output=args.output or BASE/'output'/args.profile
    if args.command in ('append','validate','bundle','docs') and args.output is None and (BASE/'output'/'current.json').exists():
        output=BASE/json.loads((BASE/'output'/'current.json').read_text())['dataset_path']
    if args.command in ('load','validate','bundle'):
        config=json.loads((output/'manifest.json').read_text())['config']
    if args.command=='docs' and (output/'manifest.json').exists():
        config=json.loads((output/'manifest.json').read_text())['config']
    if (args.start_date or args.end_date or args.allow_future) and args.command not in ('build','append'):
        p.error('Date flags are only valid for build/append; other commands use the dataset manifest')
    if args.dry_run and args.command!='append':p.error('--dry-run is only valid for append')
    if args.command=='build':
        if args.start_date:config['start_date']=dt.date.fromisoformat(args.start_date).isoformat()
        if args.end_date:config['end_date']=dt.date.fromisoformat(args.end_date).isoformat()
        if args.allow_future:config['allow_future']=True
    if args.command=='build':
        build(config,output)
    if args.command in ('build','docs'):
        from knowledge import render
        render(config)
    if args.command=='load':load(ClickHouse(args.env_file),output,config)
    if args.command=='validate':validate(ClickHouse(args.env_file),config,output)
    if args.command=='bundle':bundle(output,BASE/'output'/'retail-data-bundle.tar.gz')
    if args.command=='append':
        if not args.end_date:p.error('append requires --end-date')
        candidate=args.next_output or BASE/'output'/f'extended-{args.end_date}'
        append(ClickHouse(args.env_file),output,candidate,args.end_date,args.start_date,args.allow_future,args.dry_run)


if __name__=='__main__':main()
