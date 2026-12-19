from pathlib import Path
import contextlib, hashlib, json, os, secrets, sqlite3, time, uuid

ROOT = Path(os.environ.get('SHERLOCK_DATA', Path(__file__).resolve().parents[2]/'data')).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
EVIDENCE = ROOT / 'evidence'; EVIDENCE.mkdir(exist_ok=True)
DB = ROOT / 'sherlock.sqlite3'
STEPS = ('Receive the Case','Understand the Incident','Define Investigation Questions','Develop Possible Hypotheses','Identify Potential Evidence Sources','Collect and Preserve Evidence','Examine the Evidence','Connect and Correlate Evidence','Identify Contradictions and Inconsistencies','Verify the Findings','Reconstruct the Sequence of Events','Identify Missing Information and Investigate Further','Prepare the Investigation Report','Present the Findings and Submit the Report')

def uid(): return str(uuid.uuid4())
def now(): return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
def dumps(v): return json.dumps(v,ensure_ascii=False)
def loads(v): return json.loads(v)

@contextlib.contextmanager
def db():
    con=sqlite3.connect(DB, timeout=15); con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON'); con.execute('PRAGMA busy_timeout=15000')
    try:
        yield con; con.commit()
    except BaseException:
        con.rollback(); raise
    finally: con.close()

def init():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE NOT NULL,password TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id),expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,owner TEXT REFERENCES users(id),title TEXT NOT NULL,description TEXT NOT NULL,investigator TEXT NOT NULL,created TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY,case_id TEXT REFERENCES cases(id),kind TEXT NOT NULL,text TEXT NOT NULL,status TEXT NOT NULL,refs TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY,case_id TEXT REFERENCES cases(id),filename TEXT NOT NULL,sha256 TEXT NOT NULL,size INTEGER NOT NULL,modality TEXT NOT NULL,source TEXT NOT NULL,created TEXT NOT NULL,status TEXT NOT NULL,details TEXT NOT NULL,UNIQUE(case_id,sha256));
        CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY,case_id TEXT REFERENCES cases(id),evidence_id TEXT REFERENCES evidence(id),locator TEXT NOT NULL,text TEXT NOT NULL,method TEXT NOT NULL,kind TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS relations(id TEXT PRIMARY KEY,case_id TEXT REFERENCES cases(id),left_id TEXT REFERENCES observations(id),right_id TEXT REFERENCES observations(id),kind TEXT NOT NULL,reason TEXT NOT NULL,status TEXT NOT NULL,UNIQUE(case_id,left_id,right_id,kind));
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,case_id TEXT REFERENCES cases(id),evidence_id TEXT REFERENCES evidence(id),status TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,message TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS completed(case_id TEXT REFERENCES cases(id),step INTEGER NOT NULL,created TEXT NOT NULL,PRIMARY KEY(case_id,step));
        CREATE TABLE IF NOT EXISTS audits(id INTEGER PRIMARY KEY AUTOINCREMENT,case_id TEXT REFERENCES cases(id),actor TEXT NOT NULL,action TEXT NOT NULL,detail TEXT NOT NULL,created TEXT NOT NULL,previous_hash TEXT NOT NULL,hash TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS obs_case ON observations(case_id);
        CREATE INDEX IF NOT EXISTS evidence_case ON evidence(case_id);
        CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status,created);
        ''')
        c.execute("UPDATE jobs SET status='queued',message='Recovered after restart' WHERE status='running'")
        c.execute("UPDATE evidence SET status='queued' WHERE id IN (SELECT evidence_id FROM jobs WHERE status='queued')")

def hash_password(password):
    try:
        from argon2 import PasswordHasher
        return PasswordHasher().hash(password)
    except ImportError:
        salt=secrets.token_bytes(16); out=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1)
        return f'scrypt${salt.hex()}${out.hex()}'

def verify_password(password, stored):
    try:
        if stored.startswith('scrypt$'):
            _,salt,expected=stored.split('$'); out=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1)
            return secrets.compare_digest(out.hex(),expected)
        from argon2 import PasswordHasher
        return PasswordHasher().verify(stored,password)
    except Exception: return False

def audit(c,case,actor,action,detail):
    last=c.execute('SELECT hash FROM audits WHERE case_id=? ORDER BY id DESC LIMIT 1',(case,)).fetchone()
    prev=last['hash'] if last else '0'*64; stamp=now(); raw=dumps([case,actor,action,detail,stamp,prev])
    digest=hashlib.sha256(raw.encode()).hexdigest()
    c.execute('INSERT INTO audits(case_id,actor,action,detail,created,previous_hash,hash) VALUES(?,?,?,?,?,?,?)',(case,actor,action,detail,stamp,prev,digest))

def dicts(rows): return [dict(x) for x in rows]

def verify_audit(rows):
    prev='0'*64
    for r in rows:
        digest=hashlib.sha256(dumps([r['case_id'],r['actor'],r['action'],r['detail'],r['created'],prev]).encode()).hexdigest()
        if r['previous_hash']!=prev or r['hash']!=digest: return False
        prev=digest
    return True
