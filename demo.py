"""Exercise a local HTTP API with retries and transactional checkpoints."""
import json
from pathlib import Path
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import urlopen

def fetch(base, cursor):
    for attempt in range(3):
        try:
            with urlopen(base + '?' + urlencode({'cursor': cursor}), timeout=2) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError) as exc:
            if attempt == 2 or isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            sleep(.05 * 2 ** attempt)

def ingest(db, base, max_pages=None):
    db.executescript("""
        create table if not exists books (id integer primary key, title text not null);
        create table if not exists checkpoint (id integer primary key, cursor text);
        insert or ignore into checkpoint values (1,'start');
    """)
    cursor, = db.execute('select cursor from checkpoint').fetchone()
    count = 0
    visited = set()
    while cursor is not None and (max_pages is None or count < max_pages):
        if cursor in visited:
            raise ValueError('Repeated cursor')
        visited.add(cursor)
        page = fetch(base, cursor)
        following = page['next']
        if following in visited:
            raise ValueError('Repeated cursor')
        with db:
            db.executemany('insert into books values (?, ?) on conflict(id) do update set title=excluded.title',
                           [(book['id'], book['title']) for book in page['items']])
            db.execute('update checkpoint set cursor=? where id=1', (following,))
        cursor = following
        count += 1
    return count

def verify():
    pages = json.loads(Path(__file__).with_name('pages.json').read_text())
    requested = []

    class Catalog(BaseHTTPRequestHandler):
        def do_GET(self):
            cursor = parse_qs(urlsplit(self.path).query).get('cursor', [''])[0]
            requested.append(cursor)
            if cursor == 'second' and requested.count(cursor) == 1:
                self.send_error(503)
            elif cursor not in pages:
                self.send_error(404)
            else:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(pages[cursor]).encode())
        def log_message(self, *_):
            pass

    with HTTPServer(('127.0.0.1', 0), Catalog) as server, TemporaryDirectory() as temp:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            base = f'http://127.0.0.1:{server.server_port}/books'
            db_path = Path(temp) / 'staging.sqlite'
            with sqlite3.connect(db_path) as db:
                assert ingest(db, base, max_pages=1) == 1
            db.close()
            with sqlite3.connect(db_path) as db:
                assert ingest(db, base) == 1
                assert ingest(db, base) == 0
                rows = db.execute('select * from books order by id').fetchall()
                assert rows == [(1, 'Atlas'), (2, 'Rivers'), (3, 'Clouds')]
                assert requested == ['start', 'second', 'second']
                print('HTTP requests:', requested)
                print('Staged books:', rows)
            db.close()
        finally:
            server.shutdown()
            worker.join()

if __name__ == '__main__':
    verify()
