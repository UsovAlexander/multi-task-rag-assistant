"""Restore a trusted private data bundle without original databases or model inference."""
import argparse
import gzip
import hashlib
import json
import re
import tarfile
from pathlib import Path

from ch import ClickHouse, qi
from run import BASE, load, validate
from hr import annotate, fingerprint


def restore(ch, bundle_path, destination, hr_only=False):
    expected_path=Path(str(bundle_path)+'.sha256')
    if not expected_path.exists():raise ValueError('Require adjacent .sha256 file')
    if hashlib.sha256(bundle_path.read_bytes()).hexdigest()!=expected_path.read_text().split()[0]:
        raise ValueError('Bundle checksum mismatch')
    if destination.exists():raise ValueError('Restore directory must not exist')
    destination.mkdir(parents=True)
    with tarfile.open(bundle_path,'r:gz') as tar:
        for member in tar.getmembers():
            p=Path(member.name)
            if p.is_absolute() or '..' in p.parts or p.parts[0] not in {'dataset','hr','knowledge','sql'} or not member.isfile():
                raise ValueError('Unsafe archive member')
        tar.extractall(destination,filter='data')
    dataset=destination/'dataset';config=json.loads((dataset/'manifest.json').read_text())['config']
    # Preflight HH before loading any records; no partial append on an existing dataset.
    hr=destination/'hr'
    if hr_only and not hr.exists():raise ValueError('This bundle has no completed HR data')
    if hr.exists():
        meta=json.loads((hr/'source_manifest.json').read_text())
        timezone=ch.rows('SELECT timezone() timezone')[0]['timezone']
        if any(entry.get('source_timezone')!=timezone for entry in meta.values()):
            raise ValueError('HH DateTime source timezone differs; configure target ClickHouse to source timezone before restore')
        for lang in ('ru','en'):
            db='retail_data_'+lang;ch.execute(f'CREATE DATABASE IF NOT EXISTS {db}')
            existing={r['name'] for r in ch.rows(f"SELECT name FROM system.tables WHERE database='{db}'")}
            for table in ('hh_vacancies','hh_resumes'):
                if table in existing and ch.count(db,table):raise ValueError('HR restore requires empty target tables')
    if not hr_only:load(ch,dataset,config)
    if hr.exists():
        meta=json.loads((hr/'source_manifest.json').read_text())
        for lang in ('ru','en'):
            db='retail_data_'+lang
            for table,entry in meta.items():
                if table not in ('hh_vacancies','hh_resumes'):raise ValueError('Unexpected HR table')
                statement=entry.get('ddl_ru')
                if not statement:raise ValueError('Bundle lacks portable HR schema; rebuild HR snapshot metadata')
                pattern=r'^CREATE TABLE\s+`?retail_data_ru`?\.`?'+table+r'`?'
                statement,n=re.subn(pattern,f'CREATE TABLE IF NOT EXISTS {db}.{table}',statement,count=1)
                if n!=1:raise ValueError('Unexpected HH CREATE statement')
                ch.execute(statement)
                annotate(ch,db,table,lang)
                batch=[]
                with gzip.open(hr/f'{table}.{lang}.jsonl.gz','rb') as f:
                    for line in f:
                        batch.append(line)
                        if len(batch)==1000:
                            ch.execute(f'INSERT INTO {db}.{table} FORMAT JSONEachRow',b''.join(batch));batch=[]
                if batch:ch.execute(f'INSERT INTO {db}.{table} FORMAT JSONEachRow',b''.join(batch))
                if ch.count(db,table)!=int(entry['fingerprint']['n']):raise AssertionError('HR restore count mismatch')
                if lang=='ru' and fingerprint(ch,db,table)!=entry['fingerprint']:raise AssertionError('RU HR restore fingerprint mismatch')
                if lang=='en':
                    identity={'id','url','alternate_url','source','salary_currency'}
                    protected=[col['name'] for col in entry['columns'] if col['type'] not in
                               ['String','Nullable(String)','Array(String)','Array(Nullable(String))'] or col['name'] in identity]
                    fields=','.join(qi(k) for k in protected)
                    values=[ch.rows(f'SELECT count() n,toString(sum(cityHash64(tuple({fields})))) h FROM retail_data_{loc}.{table}')[0] for loc in ('ru','en')]
                    if values[0]!=values[1]:raise AssertionError('Restored HR protected values differ')
    if not hr_only:validate(ch,config,dataset)
    print('Restore completed; no default/retail_demo source or translation model required.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle',type=Path)
    p.add_argument('--env-file')
    p.add_argument('--destination',type=Path,default=BASE/'output'/'restored')
    p.add_argument('--hr-only',action='store_true',help='Restore only completed HH tables into empty HH targets')
    a=p.parse_args();restore(ClickHouse(a.env_file),a.bundle,a.destination,a.hr_only)
