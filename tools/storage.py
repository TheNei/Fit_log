"""Shared SQLite access for the CLI importer and the local read API."""
import json
import os
import tempfile
from datetime import datetime
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / 'data' / 'fitlog.sqlite3'


def initialize(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS daily_records(day TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)))')
    conn.execute('CREATE TABLE IF NOT EXISTS web_override(day TEXT PRIMARY KEY)')


def protected():
    with closing(sqlite3.connect(DB)) as c:
        initialize(c)
        return {r[0] for r in c.execute('SELECT day FROM web_override')}


def backups():
    return DB.parent / 'backups'


def snapshot(kind='daily'):
    folder=backups()
    folder.mkdir(exist_ok=True)
    stamp=datetime.now().strftime('%Y-%m-%d' if kind=='daily' else '%Y-%m-%d_%H%M%S_%f')
    target=folder/f'{kind}-{stamp}.sqlite3'
    if target.exists():
        return target
    fd,name=tempfile.mkstemp(dir=folder)
    os.close(fd)
    temp=Path(name)
    try:
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(temp)) as dest:
            src.backup(dest)
            if dest.execute('PRAGMA integrity_check').fetchone()!=('ok',):
                raise ValueError('Backup integrity check failed')
        temp.replace(target)
        for old in sorted(folder.glob(f'{kind}-*.sqlite3'))[:-30]:
            old.unlink(missing_ok=True)
        return target
    finally:
        temp.unlink(missing_ok=True)


def save(rows):
    values = [(date.fromisoformat(r['date']).isoformat(), json.dumps(r, ensure_ascii=False, allow_nan=False)) for r in rows]
    if not values or len({k for k,_ in values}) != len(values):
        raise ValueError('Empty import or duplicate dates')
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        initialize(conn)
        snapshot('change')
        locked={r[0] for r in conn.execute('SELECT day FROM web_override')}
        values=[r for r in values if r[0] not in locked]
        conn.executemany('INSERT INTO daily_records VALUES (?,?) ON CONFLICT(day) DO UPDATE SET payload=excluded.payload', values)


def records(start='0001-01-01', end='9999-12-31'):
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro', uri=True)) as conn:
        rows = conn.execute('SELECT payload FROM daily_records WHERE day BETWEEN ? AND ? ORDER BY day', (start,end))
        return [json.loads(payload) for payload, in rows]


def count():
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro', uri=True)) as conn:
        return conn.execute('SELECT count(*) FROM daily_records').fetchone()[0]
