"""Standard-library ClickHouse HTTP client. Never logs queries containing records."""
import gzip
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def qi(value):
    return '`' + value.replace('`', '\\`') + '`'


def env_values(path=None):
    values = {}
    if path:
        for line in Path(path).read_text().splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('\"\'')
    values.update({k: v for k, v in os.environ.items() if k.startswith('CH_')})
    return values


class ClickHouse:
    def __init__(self, env_file=None):
        e = env_values(env_file)
        host = e.get('CH_HOST', 'localhost')
        if not re.fullmatch(r'[\w.:-]+', host):
            raise ValueError('CH_HOST must be a hostname, without credentials or path')
        scheme = 'https' if e.get('CH_SECURE') == '1' else 'http'
        self.url = f'{scheme}://{host}:{int(e.get("CH_PORT",8123))}/'
        self.headers = {'X-ClickHouse-User': e.get('CH_USER', 'default'),
                        'X-ClickHouse-Key': e.get('CH_PASSWORD', '')}

    def execute(self, sql, data=None):
        # No automatic retry: an ambiguous failed INSERT could already be committed.
        url = self.url
        headers = dict(self.headers)
        if data is None:
            body = sql.encode()
        else:
            url += '?' + urlencode({'query': sql})
            body = gzip.compress(data)
            headers['Content-Encoding'] = 'gzip'
        try:
            with urlopen(Request(url, data=body, headers=headers), timeout=300) as r:
                return r.read().decode()
        except HTTPError as e:
            # Server responses can include offending values: do not include them in logs.
            raise RuntimeError(f'ClickHouse HTTP {e.code}; request failed; inspect server locally') from None

    def rows(self, sql):
        return [json.loads(s) for s in self.execute(sql + ' FORMAT JSONEachRow').splitlines()]

    def count(self, database, table):
        return int(self.rows(f'SELECT count() n FROM {qi(database)}.{qi(table)}')[0]['n'])


def assert_target(database):
    if database not in {'retail_data_ru', 'retail_data_en'}:
        raise ValueError('Only isolated retail_data_ru/en databases may be written')
