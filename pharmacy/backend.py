"""Mock lookup and atomic write service. All records are fictional."""
import json, sqlite3, uuid
from pathlib import Path
from contextlib import closing

SEED = Path(__file__).resolve().parents[1] / 'data' / 'prescriptions.json'
class ServiceError(Exception): pass
class Rejected(Exception): pass

class Pharmacy:
    def __init__(self, path):
        self.path = str(path)
        self.fail_next = False  # test-only injection
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS prescriptions (id TEXT PRIMARY KEY, item TEXT, refills INTEGER CHECK(refills>=0), stock INTEGER CHECK(stock>=0), delivery INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, rx TEXT, method TEXT, token TEXT UNIQUE, created TEXT DEFAULT CURRENT_TIMESTAMP)')
            db.execute('CREATE TABLE IF NOT EXISTS metadata (seeded INTEGER)')
            if not db.execute('SELECT 1 FROM metadata').fetchone():
                for row in json.loads(SEED.read_text()):
                    db.execute('INSERT INTO prescriptions VALUES (?,?,?,?,?)', tuple(row[k] for k in ('id','item','refills','stock','delivery')))
                db.execute('INSERT INTO metadata VALUES (1)')

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def lookup(self, rx):
        try:
            with closing(self.connect()) as db:
                row = db.execute('SELECT * FROM prescriptions WHERE id=?', (rx,)).fetchone()
                return dict(row) if row else None
        except sqlite3.Error as exc:
            raise ServiceError('Lookup unavailable') from exc

    @staticmethod
    def validate(row, method=None):
        if row is None: raise Rejected('No matching prescription. Check the ID.')
        if row['refills'] <= 0: raise Rejected('No refills remaining. Contact your pharmacy or prescriber.')
        if row['stock'] <= 0: raise Rejected('Item is out of stock. No request was placed.')
        if method not in (None, 'pickup', 'delivery'): raise Rejected('Choose pickup or delivery.')
        if method == 'delivery' and not row['delivery']: raise Rejected('Delivery is unavailable for this item. Choose pickup.')

    def place(self, rx, method, token, reviewed):
        if method not in ('pickup', 'delivery'): raise Rejected('Choose pickup or delivery.')
        if self.fail_next:
            self.fail_next = False
            raise ServiceError('Simulated write failure before transaction')
        try:
            with closing(self.connect()) as db, db:
                db.execute('BEGIN IMMEDIATE')
                old = db.execute('SELECT * FROM requests WHERE token=?', (token,)).fetchone()
                if old: return dict(old)
                raw = db.execute('SELECT * FROM prescriptions WHERE id=?', (rx,)).fetchone()
                row = dict(raw) if raw else None
                self.validate(row, method)
                if row != reviewed: raise Rejected('Availability changed. Review the updated details before confirming again.')
                rid = 'REF-' + uuid.uuid4().hex[:12].upper()
                db.execute('UPDATE prescriptions SET refills=refills-1, stock=stock-1 WHERE id=?', (rx,))
                db.execute('INSERT INTO requests (id,rx,method,token) VALUES (?,?,?,?)', (rid,rx,method,token))
                result = dict(db.execute('SELECT * FROM requests WHERE id=?',(rid,)).fetchone())
            return result
        except sqlite3.Error as exc:
            raise ServiceError('Write service unavailable; check request status before retrying.') from exc

    def requests(self):
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute('SELECT * FROM requests ORDER BY rowid')]
