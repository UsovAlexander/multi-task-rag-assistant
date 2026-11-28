"""Exact RU snapshots and resumable, local RU→EN translation. No record text in logs."""
import argparse
import hashlib
import gzip
import html
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from ch import ClickHouse, qi
from hr_fields import describe

BASE = Path(__file__).resolve().parent
OUT = BASE / 'output' / 'hr'
MODEL = BASE / 'output' / 'translation_model'
CYRILLIC = re.compile('[А-Яа-яЁё]')
TABLES = ('hh_vacancies', 'hh_resumes')
# IDs, provenance URLs and machine codes retain exact values; human-readable strings translate.
IDENTITY = {'id', 'url', 'alternate_url', 'source', 'salary_currency'}
PROTECT = re.compile(r'(https?://[^\s<>]+|[\w.+-]+@[\w.-]+\.[A-Za-z]+|\d+(?:[.,]\d+)*)')
HTML_TAG = re.compile(r'<!--[\s\S]*?-->|</?[A-Za-z][^>]*>')


def fingerprint(ch, db, table):
    return ch.rows(f'SELECT count() n, toString(sum(cityHash64(tuple(*)))) h '
                   f'FROM {qi(db)}.{qi(table)}')[0]


def annotate(ch,db,table,lang):
    columns=ch.rows(f'DESCRIBE TABLE {qi(db)}.{qi(table)}')
    for col in columns:
        text=describe(col['name'],lang).replace("'","\\'")
        ch.execute(f'ALTER TABLE {qi(db)}.{qi(table)} COMMENT COLUMN {qi(col["name"])} \'{text}\'')
    text='Оригинальные HR-данные: точная копия записей источника' if lang=='ru' else 'HR source records with locally machine-translated human-readable text'
    ch.execute(f'ALTER TABLE {qi(db)}.{qi(table)} MODIFY COMMENT \'{text}\'')


def parts(text):
    """Yield (source segment, needs_translation), never truncating text or HTML."""
    # Keep HTML tags and numeric/URL tokens byte-for-byte. Text between tags is sentence-split.
    for section in re.split(r'(<!--[\s\S]*?-->|</?[A-Za-z][^>]*>)', text):
        if not section:
            continue
        if HTML_TAG.fullmatch(section):
            yield section, False
            continue
        for chunk in re.split(r'(?<=[.!?;:\n])(?=\s)', section):
            for protected in PROTECT.split(chunk):
                if not protected:
                    continue
                if PROTECT.fullmatch(protected):
                    yield protected, False
                    continue
                # Keep bounded segments without cutting a word when possible.
                while len(protected) > 400:
                    cut = protected.rfind(' ', 0, 400)
                    cut = cut if cut > 0 else 400
                    yield protected[:cut], bool(CYRILLIC.search(protected[:cut]))
                    protected = protected[cut:]
                if protected:
                    yield protected, bool(CYRILLIC.search(protected))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def source_rows(table):
    with gzip.open(OUT / f'{table}.ru.jsonl.gz', 'rt', encoding='utf8') as f:
        for line in f:
            yield json.loads(line)


def snapshot(ch):
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    previous=json.loads((OUT/'source_manifest.json').read_text()) if (OUT/'source_manifest.json').exists() else {}
    for table in TABLES:
        ch.execute('CREATE DATABASE IF NOT EXISTS retail_data_ru')
        ch.execute(f'CREATE TABLE IF NOT EXISTS retail_data_ru.{table} AS default.{table}')
        count = ch.count('retail_data_ru', table)
        if count == 0:
            ch.execute(f'INSERT INTO retail_data_ru.{table} SELECT * FROM default.{table}')
        actual, expected = fingerprint(ch, 'retail_data_ru', table), fingerprint(ch, 'default', table)
        if actual != expected:
            raise RuntimeError(f'{table}: existing RU table differs from source; not overwriting')
        annotate(ch,'retail_data_ru',table,'ru')
        path = OUT / f'{table}.ru.jsonl.gz'
        if not path.exists() or previous.get(table,{}).get('json_format')!='quote-denormals-v1':
            # Client read is local and never printed; original NULLs/arrays/duplicates retained.
            content = ch.execute(f'SELECT * FROM retail_data_ru.{table} ORDER BY id, parsed_date '
                                 f'SETTINGS output_format_json_quote_denormals=1 FORMAT JSONEachRow')
            with gzip.open(path, 'wt', encoding='utf8') as f:
                f.write(content)
        manifest[table] = {'source': f'default.{table}', 'fingerprint': actual,
                           'columns': ch.rows(f'DESCRIBE TABLE retail_data_ru.{table}'),
                           'ddl_ru': ch.rows(f'SHOW CREATE TABLE retail_data_ru.{table}')[0]['statement'],
                           'source_timezone':ch.rows('SELECT timezone() timezone')[0]['timezone'],
                           'json_format':'quote-denormals-v1',
                           'snapshot_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        print(f'{table}: exact RU snapshot, {actual["n"]} rows', flush=True)
    (OUT / 'source_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))


def cache_open():
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(OUT / 'translation_cache.sqlite')
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('CREATE TABLE IF NOT EXISTS segments(source TEXT PRIMARY KEY, target TEXT)')
    return con


def plan(con):
    for table in TABLES:
        pending = []
        for row in source_rows(table):
            for key, val in row.items():
                if key in IDENTITY:
                    continue
                for text in strings(val):
                    for segment, needed in parts(text):
                        if needed:
                            pending.append((segment.strip(),))
            if len(pending) >= 10000:
                con.executemany('INSERT OR IGNORE INTO segments(source) VALUES (?)', pending)
                con.commit()
                pending = []
        con.executemany('INSERT OR IGNORE INTO segments(source) VALUES (?)', pending)
        con.commit()
    n = con.execute('SELECT count(*) FROM segments').fetchone()[0]
    print(f'Unique translation segments: {n}', flush=True)


def translate(con, device='cpu', shard=0, shards=1):
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    from transformers import AutoTokenizer
    import ctranslate2
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL / 'tokenizer'), local_files_only=True)
    translator = ctranslate2.Translator(str(MODEL / 'ct2'), device=device, compute_type='float32' if device=='mps' else 'int8',
                                        inter_threads=2, intra_threads=4)
    con.execute('CREATE TABLE IF NOT EXISTS review_flags(source TEXT PRIMARY KEY, reason TEXT)')
    con.commit()
    started, done = time.monotonic(), 0
    while True:
        rows = [r[0] for r in con.execute('SELECT source FROM segments WHERE target IS NULL AND rowid % ? = ? LIMIT 512',(shards,shard))]
        if not rows:
            break
        tokenized = [tokenizer.convert_ids_to_tokens(tokenizer.encode(html.unescape(s))) for s in rows]
        if any(len(t) > 510 for t in tokenized):
            raise RuntimeError('Translation token limit exceeded; refusing to truncate')
        results = translator.translate_batch(tokenized, beam_size=1, max_batch_size=4096,
                                             batch_type='tokens', max_decoding_length=512,
                                             no_repeat_ngram_size=3, repetition_penalty=1.1)
        values = []
        for src, result in zip(rows, results):
            if len(result.hypotheses[0]) >= 512:
                raise RuntimeError('Translation output at length limit; inspect local cache')
            target = tokenizer.decode(tokenizer.convert_tokens_to_ids(result.hypotheses[0]), skip_special_tokens=True)
            if not target.strip():
                retry=translator.translate_batch([tokenizer.convert_ids_to_tokens(tokenizer.encode(src))],beam_size=4,
                    max_decoding_length=512,no_repeat_ngram_size=3)[0]
                target=tokenizer.decode(tokenizer.convert_tokens_to_ids(retry.hypotheses[0]),skip_special_tokens=True)
                if not target.strip():
                    glossary={'и':'and','в':'in','с':'with','по':'by','от':'from','до':'to','г.':'year',
                              'г':'year','лет':'years','месяц':'month','руб.':'RUB','руб':'RUB','р.':'RUB'}
                    target=glossary.get(src.lower())
                    if target is None and len(src)<=12:
                        target=romanize(src)
                        con.execute('INSERT OR REPLACE INTO review_flags VALUES (?,?)',(src,'short-fragment transliteration after empty MT'))
                    if not target:
                        raise RuntimeError(f'Untranslated non-short segment, length={len(src)}; inspect private cache')
            values.append((target, src))
        con.executemany('UPDATE segments SET target=? WHERE source=?', values)
        con.commit()
        done += len(values)
        remaining = con.execute('SELECT count(*) FROM segments WHERE target IS NULL AND rowid % ? = ?',(shards,shard)).fetchone()[0]
        total_remaining = con.execute('SELECT count(*) FROM segments WHERE target IS NULL').fetchone()[0]
        rate = done / max(time.monotonic() - started, .01)
        status = {'translated_segments_this_run': done, 'remaining_segments': remaining,
                  'segments_per_second': round(rate, 2), 'eta_minutes': round(remaining / rate / 60, 1),
                  'model': 'Helsinki-NLP/opus-mt-ru-en', 'device':device,'shard':shard,'shards':shards,
                  'total_remaining_segments':total_remaining,'complete': total_remaining == 0}
        (OUT / f'translation_status_{shard}.json').write_text(json.dumps(status, indent=2))
        if done % 4096==0 or remaining==0:
            print(f'HR translation {device}/{shard}: {done} translated this run, {remaining} shard remaining; '
                  f'ETA {status["eta_minutes"]} min', flush=True)


def romanize(text):
    letters=dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
                     ['a','b','v','g','d','e','yo','zh','z','i','y','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya']))
    return ''.join(letters.get(c.lower(),c).capitalize() if c.isupper() else letters.get(c,c) for c in text)


def translated_value(value, cache):
    if isinstance(value, list):
        return [translated_value(v, cache) for v in value]
    if not isinstance(value, str):
        return value
    output = []
    for segment, needed in parts(value):
        if not needed:
            output.append(segment)
            continue
        target = cache[segment.strip()]
        left = segment[:len(segment) - len(segment.lstrip())]
        right = segment[len(segment.rstrip()):]
        # Escaping text nodes preserves source tags; plain strings stay plain.
        if '<' in value and '>' in value:
            target = html.escape(target, quote=False)
        output.append(left + target + right)
    return ''.join(output)


def publish(ch, con, replace=False):
    if con.execute('SELECT count(*) FROM segments WHERE target IS NULL').fetchone()[0]:
        raise RuntimeError('Incomplete translation; EN HR tables will not be populated')
    # A few proper-name/letter fragments can remain Cyrillic after MT. Romanise those
    # outputs explicitly and retain a review flag; never substitute original RU prose.
    residuals=list(con.execute('SELECT source,target FROM segments WHERE target GLOB ? ',('*[А-Яа-яЁё]*',)))
    con.execute('CREATE TABLE IF NOT EXISTS review_flags(source TEXT PRIMARY KEY, reason TEXT)')
    for source,target in residuals:
        con.execute('UPDATE segments SET target=? WHERE source=?',(romanize(target),source))
        con.execute('INSERT OR REPLACE INTO review_flags VALUES (?,?)',(source,'residual Cyrillic in MT output romanised; review recommended'))
    con.commit()
    cache = dict(con.execute('SELECT source,target FROM segments'))
    ch.execute('CREATE DATABASE IF NOT EXISTS retail_data_en')
    report = {}
    manifest=json.loads((OUT/'source_manifest.json').read_text())
    for table in TABLES:
        source_path=OUT/f'{table}.ru.jsonl.gz'
        if hashlib.sha256(source_path.read_bytes()).hexdigest()!=manifest[table]['snapshot_sha256']:
            raise RuntimeError('HR snapshot checksum mismatch')
        ch.execute(f'CREATE TABLE IF NOT EXISTS retail_data_en.{table} AS retail_data_ru.{table}')
        destination=table+'_translation_stage' if replace else table
        if replace:
            ch.execute(f'CREATE TABLE IF NOT EXISTS retail_data_en.{destination} AS retail_data_ru.{table}')
        annotate(ch,'retail_data_en',destination,'en')
        if ch.count('retail_data_en', destination):
            raise RuntimeError(f'{destination}: EN target must be empty; refusing duplicate insert')
        total, residual, narrative_residual, batch = 0, 0, 0, []
        path = OUT / f'{table}.en.jsonl.gz'
        with gzip.open(path, 'wt', encoding='utf8') as f:
            for row in source_rows(table):
                out = {k: v if k in IDENTITY else translated_value(v, cache) for k, v in row.items()}
                for k,v in row.items():
                    if k in IDENTITY or not isinstance(v,(str,list)):
                        if out[k]!=v:raise AssertionError('Non-text HR value changed')
                    if isinstance(v,list) and (len(out[k])!=len(v) or any((x is None)!=(y is None) for x,y in zip(v,out[k]))):
                        raise AssertionError('HR array shape or NULL position changed')
                residual += sum(bool(CYRILLIC.search(t)) for k,v in out.items() if k not in IDENTITY for t in strings(v))
                narrative_residual += sum(bool(CYRILLIC.search(segment)) for k,v in out.items() if k not in IDENTITY
                    for text in strings(v) for segment,needed in parts(text)
                    if not PROTECT.fullmatch(segment) and not HTML_TAG.fullmatch(segment))
                line = json.dumps(out, ensure_ascii=False)
                f.write(line + '\n');batch.append(line);total += 1
                if len(batch) >= 1000:
                    ch.execute(f'INSERT INTO retail_data_en.{destination} FORMAT JSONEachRow', '\n'.join(batch).encode())
                    batch = []
            if batch:
                ch.execute(f'INSERT INTO retail_data_en.{destination} FORMAT JSONEachRow', '\n'.join(batch).encode())
        assert ch.count('retail_data_en', destination) == total
        if narrative_residual:raise RuntimeError(f'{table}: Cyrillic narrative remains; refusing publication')
        columns=ch.rows(f'DESCRIBE TABLE retail_data_ru.{table}')
        protected=[col['name'] for col in columns if col['type'] not in
                   ['String','Nullable(String)','Array(String)','Array(Nullable(String))'] or col['name'] in IDENTITY]
        fields=','.join(qi(k) for k in protected)
        checks=[]
        for db,name in [('retail_data_ru',table),('retail_data_en',destination)]:
            checks.append(ch.rows(f'SELECT count() n,toString(sum(cityHash64(tuple({fields})))) h FROM {db}.{name}')[0])
        if checks[0]!=checks[1]:raise RuntimeError('Protected HR values differ; refusing publication')
        if replace:
            ch.execute(f'EXCHANGE TABLES retail_data_en.{table} AND retail_data_en.{destination}')
            ch.execute(f'DROP TABLE retail_data_en.{destination}')
        report[table] = {'rows': total, 'fields_with_residual_cyrillic': residual,
                         'untranslated_narrative_fields':narrative_residual,
                         'cache_fragments_flagged_for_review':con.execute('SELECT count(*) FROM review_flags').fetchone()[0],
                         'translation': 'local machine translation; not human-reviewed'}
        print(f'{table}: EN published, {total} rows, Cyrillic fields {residual}', flush=True)
    (OUT / 'publish_report.json').write_text(json.dumps(report, indent=2))
    provenance=MODEL/'model_manifest.json'
    if provenance.exists():
        (OUT/'translation_provenance.json').write_text(provenance.read_text())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['snapshot', 'plan', 'translate', 'publish', 'all'])
    parser.add_argument('--env-file')
    parser.add_argument('--device',choices=['cpu','mps'],default='cpu')
    parser.add_argument('--shard',type=int,default=0)
    parser.add_argument('--shards',type=int,default=1)
    parser.add_argument('--replace',action='store_true',help='Atomically replace only generated EN HH tables after a translation correction')
    args = parser.parse_args()
    ch = ClickHouse(args.env_file)
    if args.command in ('snapshot', 'all'):
        snapshot(ch)
    con = cache_open()
    if args.command in ('plan', 'all'):
        plan(con)
    if args.command in ('translate', 'all'):
        if not 0<=args.shard<args.shards:raise ValueError('Invalid translation shard')
        translate(con,args.device,args.shard,args.shards)
    if args.command in ('publish', 'all'):
        publish(ch, con,args.replace)
