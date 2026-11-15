"""Validate or load additive demo fixtures using the root .env (psycopg2 required).

python db/seed_full_erp.py --check  # execute + verify + retry + rollback
python db/seed_full_erp.py --apply  # data backup + execute + verify + commit
python db/seed_full_erp.py --verify # read-only checks and table counts
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import psycopg2
from psycopg2 import sql

DB_DIR = Path(__file__).resolve().parent
ROOT = DB_DIR.parent
SEED = DB_DIR / 'seed-full-erp.sql'
VERIFY = DB_DIR / 'verify-full-erp.sql'


def connect():
    config = {}
    for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            config[key.strip()] = value.strip().strip('"').strip("'")
    connection = psycopg2.connect(
        config['DB_URL'].removeprefix('jdbc:'),
        user=config['DB_USERNAME'], password=config['DB_PASSWORD'],
        connect_timeout=10, application_name='smallbiz_full_erp_seed',
    )
    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database()')
        if cursor.fetchone()[0] == 'ai':
            connection.close()
            raise RuntimeError('Refusing to seed the AI database')
    connection.rollback()
    return connection


def tables(cursor):
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    return [row[0] for row in cursor.fetchall()]


def counts(cursor):
    result = {}
    for table in tables(cursor):
        cursor.execute(sql.SQL('SELECT count(*) FROM public.{}').format(sql.Identifier(table)))
        result[table] = cursor.fetchone()[0]
    return result


def fingerprint(cursor):
    """Hash actual row contents, not just counts. Never print private row contents."""
    result = {}
    for table in tables(cursor):
        output = io.StringIO()
        query = sql.SQL('COPY (SELECT * FROM public.{} ORDER BY 1) TO STDOUT WITH CSV HEADER').format(sql.Identifier(table))
        cursor.copy_expert(query.as_string(cursor), output)
        result[table] = hashlib.sha256(output.getvalue().encode('utf-8')).hexdigest()
    return result


def existing_rows(cursor):
    result = {}
    for table in tables(cursor):
        cursor.execute(sql.SQL('SELECT * FROM public.{} ORDER BY 1').format(sql.Identifier(table)))
        columns = [col.name for col in cursor.description]
        result[table] = (columns, {row[0]: row for row in cursor.fetchall()})
    return result


def validate_preserved(cursor, original):
    for table, (columns, rows) in original.items():
        cursor.execute(sql.SQL('SELECT * FROM public.{}').format(sql.Identifier(table)))
        current = {row[0]: row for row in cursor.fetchall()}
        for key, previous in rows.items():
            actual = current.get(key)
            # The singleton's previously UNKNOWN/null demo context is explicitly filled.
            if table == 'company_info':
                skip = {'business_type', 'vat_method', 'main_industry'}
                previous = tuple(v for k, v in zip(columns, previous) if k not in skip)
                actual = tuple(v for k, v in zip(columns, actual) if k not in skip) if actual else None
            if previous != actual:
                raise RuntimeError(f'Existing row changed in {table}, key {key}; rolling back')


def backup(cursor):
    """Data-only snapshot: UTF-8 CSV per table, exact column order, sequence state.

    The existing schema is unchanged by the seed. The ZIP intentionally stays local:
    it contains existing business records and account password hashes.
    """
    directory = DB_DIR / 'backups'
    directory.mkdir(exist_ok=True)
    path = directory / f'erp-before-full-seed-{datetime.now():%Y%m%d-%H%M%S-%f}.zip'
    manifest = {'format': 'postgres-data-csv-v1', 'tables': {}, 'sequences': []}
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for table in tables(cursor):
            output = io.StringIO()
            query = sql.SQL('COPY public.{} TO STDOUT WITH CSV HEADER').format(sql.Identifier(table))
            cursor.copy_expert(query.as_string(cursor), output)
            archive.writestr(f'{table}.csv', output.getvalue())
            cursor.execute('SELECT column_name FROM information_schema.columns WHERE table_schema=\'public\' AND table_name=%s ORDER BY ordinal_position', (table,))
            manifest['tables'][table] = [row[0] for row in cursor.fetchall()]
        cursor.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='public'")
        manifest['sequences'] = cursor.fetchall()
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Backup ZIP failed integrity validation')
    return str(path.relative_to(ROOT))


def validate(cursor):
    cursor.execute(VERIFY.read_text(encoding='utf-8'))
    checks = dict(cursor.fetchall())
    failed = {key: value for key, value in checks.items() if value}
    if failed:
        raise RuntimeError(f'ERP integrity checks failed: {failed}')
    return checks


def execute_seed(cursor):
    script = SEED.read_text(encoding='utf-8')
    # The CLI owns the transaction; the SQL file can also run standalone in psql.
    script = script.replace('\nBEGIN;\n', '\n', 1)
    script = script.removesuffix('COMMIT;\n').removesuffix('COMMIT;')
    cursor.execute(script)


def remove_temp_objects(cursor):
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname LIKE 'pg_temp_%' AND tablename LIKE 'demo_%'")
    for (name,) in cursor.fetchall():
        cursor.execute(sql.SQL('DROP TABLE pg_temp.{}').format(sql.Identifier(name)))
    cursor.execute('DROP FUNCTION IF EXISTS pg_temp.demo_rule(text,date,numeric)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    connection = connect()
    report = {'mode': 'apply' if args.apply else 'verify' if args.verify else 'check'}
    try:
        if args.verify:
            connection.set_session(readonly=True)
        else:
            connection.set_session(isolation_level='REPEATABLE READ')
        with connection.cursor() as cursor:
            report['before'] = counts(cursor)
            if args.verify:
                report['checks'] = validate(cursor)
                report['after'] = report['before']
            else:
                cursor.execute('SELECT pg_advisory_xact_lock(20261115,1)')
                original = existing_rows(cursor)
                if args.apply:
                    report['backup'] = backup(cursor)
                execute_seed(cursor)
                report['checks'] = validate(cursor)
                validate_preserved(cursor, original)
                report['existing_rows_preserved'] = True
                report['after'] = counts(cursor)
                first = fingerprint(cursor)
                remove_temp_objects(cursor)
                execute_seed(cursor)
                validate(cursor)
                if first != fingerprint(cursor):
                    raise RuntimeError('Second seed run changed existing data; rolling back')
                report['idempotent'] = True
        if args.apply:
            connection.commit()
        else:
            connection.rollback()
        report['committed'] = bool(args.apply)
        report['checked_at'] = datetime.now().isoformat(timespec='seconds')
        if args.apply:
            (DB_DIR / 'seed-full-erp-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'{type(error).__name__}: {error}', file=sys.stderr)
        sys.exit(1)
