import json, os, sqlite3
from pathlib import Path

def data_dir():
    base=Path(os.environ.get("APPDATA")) if os.name=="nt" and os.environ.get("APPDATA") else Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))
    path=base/"NetInspector"; path.mkdir(parents=True,exist_ok=True); return path

class Store:
    def __init__(self,path=None):
        self.path=Path(path) if path else data_dir()/"netinspector.sqlite3"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, kind TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)")
    def _db(self): return sqlite3.connect(self.path)
    def get(self,key,default=None):
        with self._db() as db: row=db.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
        return json.loads(row[0]) if row else default
    def set(self,key,value):
        with self._db() as db: db.execute("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(value)))
    def add_history(self,kind,payload):
        with self._db() as db: db.execute("INSERT INTO history(kind,payload) VALUES (?,?)",(kind,json.dumps(payload)))
    def history(self,limit=100):
        with self._db() as db: rows=db.execute("SELECT kind,created,payload FROM history ORDER BY id DESC LIMIT ?",(limit,)).fetchall()
        return [{"kind":k,"created":d,"payload":json.loads(p)} for k,d,p in rows]
    def clear_history(self):
        with self._db() as db: db.execute("DELETE FROM history")
