#!/usr/bin/env python3
"""scripts/upsert_jobpostings_from_csv.py

Read a CSV file with headers and upsert rows into the `JobPosting` table.

Supported headers (case-insensitive): id,title,description,location,source,url,created_at

Usage examples:
    python scripts/upsert_jobpostings_from_csv.py --file /path/to/uk_gov_jobs.csv --max 200
    python scripts/upsert_jobpostings_from_csv.py --file /path/to/uk_gov_jobs.csv --replace-table

Notes:
    - Runs inside the Flask app context to access models and DB.
    - By default it updates existing rows (overwrite), use `--no-overwrite` to skip updating existing rows.
    - Use `--no-commit` for a dry-run that does not write to the DB.
"""
import argparse
import csv
import os
import sys
from dateutil import parser as dateparser

# ensure repo root is importable
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import app, db, JobPosting, build_job_index


def parse_created_at(val):
    if not val:
        return None
    if isinstance(val, str):
        try:
            return dateparser.parse(val)
        except Exception:
            return None
    return val


def upsert_from_csv(path, replace_table=False, max_rows=1000, commit=True, overwrite=True, delimiter=','):
    if not os.path.exists(path):
        print('File not found:', path)
        return

    inserted = 0
    updated = 0
    skipped = 0

    # use newline='' to allow csv module to handle newlines inside quoted fields
    with open(path, 'r', encoding='utf-8', errors='replace', newline='') as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        headers = [h.strip().lower() for h in (reader.fieldnames or [])]

        with app.app_context():
            if replace_table:
                print('Replacing `job_posting` table: deleting existing rows...')
                try:
                    num = db.session.query(JobPosting).delete()
                    db.session.commit()
                    print('Deleted', num, 'rows')
                except Exception as e:
                    db.session.rollback()
                    print('Failed to clear table:', e)

            for row in reader:
                if inserted + updated >= max_rows:
                    break
                # normalize keys and values
                r = { (k.strip().lower() if k else ''): (v or '').strip() for k, v in row.items() }
                url = r.get('url') or None
                rid = r.get('id') or None
                title = r.get('title') or (url and url.split('/')[-1]) or 'untitled'

                existing = None
                if url:
                    existing = JobPosting.query.filter(JobPosting.url == url).first()
                if not existing and rid:
                    try:
                        existing = JobPosting.query.get(int(rid))
                    except Exception:
                        existing = None

                if existing:
                    if overwrite:
                        changed = False
                        if r.get('title') and (not existing.title or existing.title != r.get('title')):
                            existing.title = r.get('title')[:500]; changed = True
                        if r.get('description') and (not existing.description or existing.description != r.get('description')):
                            existing.description = r.get('description'); changed = True
                        if r.get('location') and (not existing.location or existing.location != r.get('location')):
                            existing.location = r.get('location'); changed = True
                        if r.get('source') and (not existing.source or existing.source != r.get('source')):
                            existing.source = r.get('source'); changed = True
                        if r.get('url') and (not existing.url or existing.url != r.get('url')):
                            existing.url = r.get('url'); changed = True
                        if r.get('created_at'):
                            ca = parse_created_at(r.get('created_at'))
                            if ca: existing.created_at = ca; changed = True
                        if changed:
                            try:
                                if commit:
                                    db.session.add(existing); db.session.commit()
                                updated += 1
                                print(f'Updated: {existing.id} {existing.url}')
                            except Exception as e:
                                db.session.rollback(); print('Failed update:', e)
                    else:
                        skipped += 1
                    continue

                # insert new
                jp = JobPosting(
                    title=title[:500],
                    description=(r.get('description') or None),
                    location=(r.get('location') or None),
                    source=(r.get('source') or None),
                    url=(url or None)
                )
                if 'created_at' in r and r.get('created_at'):
                    ca = parse_created_at(r.get('created_at'))
                    if ca:
                        jp.created_at = ca
                try:
                    if commit:
                        db.session.add(jp); db.session.commit()
                    else:
                        # emulate id assignment for dry-run (no commit)
                        jp.id = '(dry-run)'
                    inserted += 1
                    print(f'Inserted: {jp.id} {jp.url}')
                except Exception as e:
                    db.session.rollback(); print('DB insert failed:', e)

    with app.app_context():
        n_docs, n_tokens, used_bm25 = build_job_index()
    print(f'Done. inserted={inserted} updated={updated} skipped={skipped}. Index: {n_docs} docs, {n_tokens} tokens, bm25={used_bm25}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', '-f', required=True, help='Path to CSV file')
    parser.add_argument('--replace-table', action='store_true', help='Delete and replace the whole job_posting table')
    parser.add_argument('--max', type=int, default=1000, help='Maximum rows to process')
    parser.add_argument('--no-commit', dest='commit', action='store_false', help='Do not commit DB changes (dry-run)')
    parser.add_argument('--no-overwrite', dest='overwrite', action='store_false', help='Do not overwrite existing rows (skip)')
    parser.add_argument('--delimiter', default=',', help='CSV delimiter (default: ,)')
    args = parser.parse_args()
    upsert_from_csv(args.file, replace_table=args.replace_table, max_rows=args.max, commit=args.commit, overwrite=args.overwrite, delimiter=args.delimiter)


if __name__ == '__main__':
    main()
#!/usr/bin/env python3
"""
scripts/upsert_jobpostings_from_csv.py

Read a CSV with headers and upsert rows into the `JobPosting` table.

Behavior:
- Match existing rows by `url` (preferred) or by title if URL missing.
- Update fields that are missing in the DB, or overwrite when `--overwrite` is passed.

Usage:
  .venv/bin/python scripts/upsert_jobpostings_from_csv.py --file "id,title,description,location,source,url.csv" --max 200

"""
import argparse
import csv
import os
import sys
from dateutil import parser as dateparser

# ensure project root on sys.path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import app, db, JobPosting, build_job_index


def parse_row(row):
    return {
        'id': row.get('id','').strip(),
        'title': (row.get('title') or '').strip(),
        'description': (row.get('description') or '').strip(),
        'location': (row.get('location') or '').strip(),
        'source': (row.get('source') or '').strip() or 'ingest',
        'url': (row.get('url') or '').strip(),
        'created_at': (row.get('created_at') or '').strip()
    }


def upsert_from_file(path, max_rows=200, overwrite=False):
    added = 0
    updated = 0
    with app.app_context():
        if not os.path.exists(path):
            print('File not found:', path); return
        with open(path, 'r', encoding='utf-8') as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                if (added + updated) >= max_rows:
                    break
                item = parse_row(row)
                url = item['url']

                existing = None
                if url:
                    existing = JobPosting.query.filter(JobPosting.url == url).first()
                if not existing and item['title']:
                    existing = JobPosting.query.filter(JobPosting.title == item['title']).first()

                if existing:
                    changed = False
                    # fields to consider
                    for f in ('title','description','location','source'):
                        val = item.get(f)
                        if not val:
                            continue
                        cur = getattr(existing, f) or ''
                        if overwrite or not cur:
                            setattr(existing, f, val[:500] if f=='title' else (val or None))
                            changed = True
                    # created_at
                    if item.get('created_at'):
                        try:
                            dt = dateparser.parse(item['created_at'])
                            existing.created_at = dt
                            changed = True
                        except Exception:
                            pass
                    # update url when missing
                    if item.get('url') and not existing.url:
                        existing.url = item['url']
                        changed = True
                    if changed:
                        try:
                            db.session.add(existing); db.session.commit(); updated += 1
                            print('Updated:', existing.id, existing.url)
                        except Exception as e:
                            db.session.rollback(); print('Update error:', e)
                    else:
                        # nothing to do
                        pass
                else:
                    # insert new
                    title = item.get('title') or (item.get('url') and item.get('url').split('/')[-1]) or 'ingest'
                    jp = JobPosting(title=title[:500], description=item.get('description') or None,
                                    location=item.get('location') or None, source=item.get('source') or None,
                                    url=item.get('url') or None)
                    if item.get('created_at'):
                        try:
                            jp.created_at = dateparser.parse(item['created_at'])
                        except Exception:
                            pass
                    try:
                        db.session.add(jp); db.session.commit(); added += 1
                        print('Inserted:', jp.id, jp.url)
                    except Exception as e:
                        db.session.rollback(); print('Insert error:', e)

        # rebuild index
        n_docs, n_tokens, used_bm25 = build_job_index()
        print('Rebuilt index:', n_docs, 'docs,', n_tokens, 'tokens, bm25=', used_bm25)
    print('Done. Inserted:', added, 'Updated:', updated)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--file', '-f', required=True)
    p.add_argument('--max', type=int, default=200)
    p.add_argument('--overwrite', action='store_true', help='Overwrite existing non-empty fields')
    args = p.parse_args()
    upsert_from_file(args.file, max_rows=args.max, overwrite=args.overwrite)


if __name__ == '__main__':
    main()
