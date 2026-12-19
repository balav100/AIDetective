import asyncio, contextlib, hashlib, hmac, json, os, secrets, threading, time, urllib.parse, tempfile, shutil, zipfile
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Depends
from fastapi.responses import FileResponse, JSONResponse, Response, HTMLResponse
from pydantic import BaseModel, Field
from . import storage as s, intelligence as intel
from .examination import identify, CLOUD, MODEL

BASE=Path(__file__).resolve().parents[2]
RESEARCH=Path(os.getenv('SHERLOCK_RESEARCH_DIR',BASE/'portal-b/site')).resolve()
IMPORTED=s.ROOT/'private-research';RESEARCH_LIMIT=180*1024*1024
DIST=BASE/'frontend/dist'
MAX_BYTES=int(os.getenv('SHERLOCK_MAX_UPLOAD_MB','25'))*1024*1024
COOKIE='sherlock_session'; TTL=8*3600
STOP=threading.Event()

def worker():
    while not STOP.is_set():
        try: worked=intel.process_next()
        except Exception: worked=False
        if not worked: STOP.wait(1.0)

@contextlib.asynccontextmanager
async def lifespan(app):
    s.init(); STOP.clear()
    pw=os.getenv('SHERLOCK_ADMIN_PASSWORD')
    if pw:
        if len(pw)<12: raise RuntimeError('SHERLOCK_ADMIN_PASSWORD must contain at least 12 characters')
        with s.db() as c:
            name=os.getenv('SHERLOCK_ADMIN_USER','investigator')
            if not c.execute('SELECT 1 FROM users WHERE username=?',(name,)).fetchone():
                c.execute('INSERT INTO users VALUES(?,?,?,?)',(s.uid(),name,s.hash_password(pw),s.now()))
    t=threading.Thread(target=worker,daemon=True,name='evidence-worker');t.start()
    yield
    STOP.set();t.join(timeout=2)

app=FastAPI(title='Mr. Sherlock',lifespan=lifespan,docs_url=None,redoc_url=None)

@app.middleware('http')
async def guard(req,call_next):
    if req.method not in ('GET','HEAD','OPTIONS'):
        origin=req.headers.get('origin')
        if origin and urllib.parse.urlparse(origin).netloc != req.headers.get('host'):
            # Vite development proxy preserves the browser host in normal operation.
            if CLOUD or urllib.parse.urlparse(origin).hostname not in ('localhost','127.0.0.1'):
                return JSONResponse({'detail':'Cross-origin request denied'},403)
    res=await call_next(req);res.headers['X-Content-Type-Options']='nosniff';res.headers['Referrer-Policy']='same-origin'
    res.headers['X-Frame-Options']='SAMEORIGIN';res.headers['Cache-Control']='no-store' if req.url.path.startswith(('/api','/research')) else 'no-cache'
    return res

class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=80)
    password:str=Field(min_length=12,max_length=256)
class CaseIn(BaseModel):
    title:str=Field(min_length=2,max_length=160)
    description:str=Field(default='',max_length=15000)
    investigator:str=Field(min_length=1,max_length=160)
class EntryIn(BaseModel):
    kind:str
    text:str=Field(min_length=1,max_length=12000)
    status:str='draft'
    refs:list[str]=Field(default_factory=list,max_length=100)
class AskIn(BaseModel):
    question:str=Field(min_length=3,max_length=2000)
    model_assisted:bool=False
    semantic:bool=False
class CompareIn(BaseModel):
    left:str
    right:str
class ReviewIn(BaseModel): status:str; reason:str=Field(min_length=1,max_length=1000)

def login_session(c,user,response):
    token=secrets.token_urlsafe(32); digest=hashlib.sha256(token.encode()).hexdigest()
    c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),))
    c.execute('INSERT INTO sessions VALUES(?,?,?)',(digest,user['id'],time.time()+TTL))
    response.set_cookie(COOKIE,token,httponly=True,secure=CLOUD,samesite='strict',max_age=TTL,path='/')
    return response

def user(req:Request):
    token=req.cookies.get(COOKIE)
    if not token: raise HTTPException(401,'Sign in to continue')
    with s.db() as c:
        r=c.execute('SELECT u.id,u.username FROM sessions x JOIN users u ON x.user_id=u.id WHERE x.digest=? AND x.expires>?',(hashlib.sha256(token.encode()).hexdigest(),time.time())).fetchone()
    if not r: raise HTTPException(401,'Session expired')
    return dict(r)

def owned(c,case,u):
    r=c.execute('SELECT * FROM cases WHERE id=? AND owner=?',(case,u['id'])).fetchone()
    if not r: raise HTTPException(404,'Case not found')
    return dict(r)

def research_data_root():return IMPORTED if (IMPORTED/'research-data.json').is_file() else RESEARCH

@app.get('/api/health')
def health(): return {'status':'ok','profile':'cloud' if CLOUD else 'local','model':None if CLOUD else MODEL,'storage':'ephemeral' if CLOUD else 'local','research_available':(research_data_root()/'research-data.json').is_file()}

@app.get('/api/auth/status')
def auth_status(req:Request):
    with s.db() as c: count=c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    try: u=user(req)
    except HTTPException: u=None
    return {'user':u,'setup_available':not CLOUD and count==0,'profile':'cloud' if CLOUD else 'local'}

@app.post('/api/auth/setup')
def setup(body:Credentials):
    if CLOUD: raise HTTPException(403,'Cloud administrator must be configured through environment variables')
    with s.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM users LIMIT 1').fetchone(): raise HTTPException(409,'Investigator account already exists')
        u={'id':s.uid(),'username':body.username.strip()}
        c.execute('INSERT INTO users VALUES(?,?,?,?)',(u['id'],u['username'],s.hash_password(body.password),s.now()))
        return login_session(c,u,JSONResponse({'user':u}))

@app.post('/api/auth/login')
def login(body:Credentials):
    with s.db() as c:
        r=c.execute('SELECT * FROM users WHERE username=?',(body.username.strip(),)).fetchone()
        if not r or not s.verify_password(body.password,r['password']): raise HTTPException(401,'Invalid credentials')
        u={'id':r['id'],'username':r['username']}
        return login_session(c,u,JSONResponse({'user':u}))

@app.post('/api/auth/logout')
def logout(req:Request):
    token=req.cookies.get(COOKIE,'');
    with s.db() as c: c.execute('DELETE FROM sessions WHERE digest=?',(hashlib.sha256(token.encode()).hexdigest(),))
    res=JSONResponse({'ok':True});res.delete_cookie(COOKIE);return res

@app.get('/api/cases')
def cases(u=Depends(user)):
    with s.db() as c: return s.dicts(c.execute('SELECT c.*,(SELECT COUNT(*) FROM evidence e WHERE e.case_id=c.id) evidence_count,(SELECT COUNT(*) FROM completed x WHERE x.case_id=c.id) completed_count FROM cases c WHERE owner=? ORDER BY created DESC',(u['id'],)))

@app.post('/api/cases',status_code=201)
def create_case(body:CaseIn,u=Depends(user)):
    i=s.uid()
    with s.db() as c:
        c.execute('INSERT INTO cases(id,owner,title,description,investigator,created) VALUES(?,?,?,?,?,?)',(i,u['id'],body.title.strip(),body.description,body.investigator,s.now()))
        c.execute('INSERT INTO completed VALUES(?,?,?)',(i,1,s.now()));s.audit(c,i,u['username'],'case created',body.title)
    return {'id':i}

def snapshot(c,case,u):
    result=owned(c,case,u)
    for label,table in [('entries','entries'),('evidence','evidence'),('jobs','jobs'),('relations','relations'),('audit','audits')]:
        result[label]=s.dicts(c.execute(f'SELECT * FROM {table} WHERE case_id=? ORDER BY '+('id' if table in ('relations','audits') else 'created'),(case,)))
    for e in result['entries']: e['refs']=s.loads(e['refs'])
    for e in result['evidence']: e['details']=s.loads(e['details'])
    result['observations']=s.dicts(c.execute('SELECT o.*,e.filename,e.modality FROM observations o JOIN evidence e ON o.evidence_id=e.id WHERE o.case_id=? ORDER BY o.created',(case,)))
    result['completed']=[r[0] for r in c.execute('SELECT step FROM completed WHERE case_id=? ORDER BY step',(case,))]
    result['timeline']=intel.timeline(result['observations']);result['graph']=intel.graph(result['observations'],result['relations']);result['audit_valid']=s.verify_audit(result['audit']);result['anomalies']=intel.anomaly_flags(result['observations'])
    return result

@app.get('/api/cases/{case}')
def get_case(case:str,u=Depends(user)):
    with s.db() as c: return snapshot(c,case,u)

KINDS={'incident','question','hypothesis','source','finding','gap','report_note','what_if','review'}
@app.post('/api/cases/{case}/entries',status_code=201)
def add_entry(case:str,body:EntryIn,u=Depends(user)):
    if body.kind not in KINDS: raise HTTPException(400,'Invalid entry type')
    with s.db() as c:
        owned(c,case,u)
        for ref in body.refs:
            if not c.execute('SELECT 1 FROM observations WHERE id=? AND case_id=?',(ref,case)).fetchone(): raise HTTPException(400,'Observation reference not found in case')
        if body.kind=='finding' and body.status=='verified' and not body.refs: raise HTTPException(400,'Verified findings require an original observation reference and human review')
        if body.kind=='finding' and body.status=='verified':
            count=c.execute('SELECT COUNT(*) FROM observations WHERE id IN ('+','.join('?' for _ in body.refs)+") AND kind='extracted'",body.refs).fetchone()[0]
            if count==0: raise HTTPException(400,'Model-only interpretations cannot support a verified finding')
        status=body.status if body.status in ('draft','open','provisional','verified','rejected','resolved','hypothetical') else 'draft'
        if body.kind=='what_if': status='hypothetical'
        if body.kind=='hypothesis' and status=='verified': status='provisional'
        i=s.uid();c.execute('INSERT INTO entries VALUES(?,?,?,?,?,?,?)',(i,case,body.kind,body.text,status,s.dumps(body.refs),s.now()));s.audit(c,case,u['username'],'entry recorded',f'{body.kind} · {i} · {status}')
    return {'id':i}

@app.post('/api/cases/{case}/evidence',status_code=201)
async def upload(case:str,file:UploadFile=File(...),source:str=Form(''),u=Depends(user)):
    with s.db() as c: owned(c,case,u)
    filename=Path((file.filename or 'evidence').replace('\\','/')).name[:220]
    head=await file.read(4096); await file.seek(0)
    try: modality=identify(filename,head)
    except ValueError as e: raise HTTPException(415,str(e))
    evidence_id=s.uid();tmp=s.EVIDENCE/(evidence_id+'.pending'); target=s.EVIDENCE/evidence_id; dig=hashlib.sha256();size=0
    try:
        with tmp.open('xb') as out:
            while block:=await file.read(1024*1024):
                size+=len(block)
                if size>MAX_BYTES: raise HTTPException(413,'File exceeds configured upload limit')
                dig.update(block);out.write(block)
        if not size: raise HTTPException(400,'Empty evidence file')
        with s.db() as c:
            c.execute('BEGIN IMMEDIATE');owned(c,case,u)
            duplicate=c.execute('SELECT id FROM evidence WHERE case_id=? AND sha256=?',(case,dig.hexdigest())).fetchone()
            if duplicate: raise HTTPException(409,f'Duplicate original evidence: {duplicate[0]}')
            tmp.replace(target); c.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?,?)',(evidence_id,case,filename,dig.hexdigest(),size,modality,source[:3000],s.now(),'queued','{}'))
            job=s.uid();c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)',(job,case,evidence_id,'queued',0,'Waiting for examination',s.now(),s.now()));s.audit(c,case,u['username'],'evidence preserved',f'{evidence_id} SHA-256 {dig.hexdigest()}')
        return {'id':evidence_id,'job':job,'sha256':dig.hexdigest()}
    except BaseException:
        tmp.unlink(missing_ok=True)
        with s.db() as c: exists=c.execute('SELECT 1 FROM evidence WHERE id=?',(evidence_id,)).fetchone()
        if not exists: target.unlink(missing_ok=True)
        raise

@app.get('/api/cases/{case}/evidence/{eid}/download')
def original(case:str,eid:str,u=Depends(user)):
    with s.db() as c:
        owned(c,case,u);e=c.execute('SELECT * FROM evidence WHERE id=? AND case_id=?',(eid,case)).fetchone()
        if not e: raise HTTPException(404,'Evidence not found')
        p=s.EVIDENCE/eid
        with p.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=e['sha256']: raise HTTPException(409,'Original integrity mismatch')
        s.audit(c,case,u['username'],'original evidence exported',eid)
    return FileResponse(p,filename=e['filename'],media_type='application/octet-stream')

@app.post('/api/cases/{case}/evidence/{eid}/retry')
def retry(case:str,eid:str,u=Depends(user)):
    with s.db() as c:
        c.execute('BEGIN IMMEDIATE');owned(c,case,u)
        e=c.execute('SELECT * FROM evidence WHERE id=? AND case_id=?',(eid,case)).fetchone()
        if not e: raise HTTPException(404,'Evidence not found')
        if e['status'] in ('queued','processing'): raise HTTPException(409,'Evidence already being examined')
        c.execute("UPDATE evidence SET status='queued' WHERE id=?",(eid,));i=s.uid();c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)',(i,case,eid,'queued',0,'Re-examination requested',s.now(),s.now()));s.audit(c,case,u['username'],'re-examination requested',eid)
    return {'job':i}

@app.post('/api/cases/{case}/correlate')
def correlate(case:str,u=Depends(user)):
    with s.db() as c: owned(c,case,u)
    count=intel.correlate(case)
    with s.db() as c: s.audit(c,case,u['username'],'correlation analysis',f'{count} candidate pairs')
    return {'candidate_pairs':count}

@app.post('/api/cases/{case}/relations/{rid}/review')
def review(case:str,rid:str,body:ReviewIn,u=Depends(user)):
    if body.status not in ('supported','contradicted','insufficient','candidate'): raise HTTPException(400,'Invalid review status')
    with s.db() as c:
        owned(c,case,u);r=c.execute('SELECT * FROM relations WHERE id=? AND case_id=?',(rid,case)).fetchone()
        if not r: raise HTTPException(404,'Relationship not found')
        c.execute('UPDATE relations SET status=? WHERE id=?',(body.status,rid));s.audit(c,case,u['username'],'relationship reviewed',f'{rid} · {body.status}: {body.reason}')
    return {'ok':True}

@app.post('/api/cases/{case}/ask')
def ask(case:str,body:AskIn,u=Depends(user)):
    with s.db() as c:
        owned(c,case,u);rows=s.dicts(c.execute('SELECT * FROM observations WHERE case_id=?',(case,)))
        s.audit(c,case,u['username'],'evidence query',body.question[:400])
    result=(intel.model_answer if body.model_assisted else intel.answer)(body.question,rows)
    if body.semantic:
        result['semantic_candidates']=intel.semantic_candidates(body.question,rows)
        if not result['semantic_candidates']:result['semantic_note']='Semantic candidate search unavailable, disabled in this profile, or no extracted evidence. No semantic results were invented.'
    return result

@app.post('/api/cases/{case}/compare')
def comparison(case:str,body:CompareIn,u=Depends(user)):
    if body.left==body.right:raise HTTPException(400,'Select two distinct evidence items')
    with s.db() as c:
        owned(c,case,u)
        for i in (body.left,body.right):
            if not c.execute('SELECT 1 FROM evidence WHERE id=? AND case_id=?',(i,case)).fetchone():raise HTTPException(404,'Evidence not found in case')
        rows=[s.dicts(c.execute('SELECT * FROM observations WHERE evidence_id=? AND case_id=?',(i,case))) for i in (body.left,body.right)]
        result=intel.compare(*rows);s.audit(c,case,u['username'],'evidence comparison',f'{body.left} / {body.right}')
    return result

@app.get('/api/cases/{case}/patterns')
def patterns(case:str,u=Depends(user)):
    with s.db() as c:
        owned(c,case,u)
        here=s.dicts(c.execute("SELECT * FROM observations WHERE case_id=? AND kind='extracted'",(case,)))
        others=s.dicts(c.execute("SELECT o.*,c.title FROM observations o JOIN cases c ON c.id=o.case_id WHERE c.owner=? AND c.id!=? AND o.kind='extracted' LIMIT 2500",(u['id'],case)))
    index={token for r in here for token in intel.identifiers(r['text'])};out=[]
    for r in others:
        match=index&intel.identifiers(r['text'])
        if match:out.append({'case_id':r['case_id'],'case_title':r['title'],'observation_id':r['id'],'locator':r['locator'],'identifiers':sorted(match),'status':'candidate only'})
    return {'matches':out[:100],'limitations':'Only your authorized cases are checked. Shared exact identifiers do not establish common identity or causation.'}

@app.post('/api/cases/{case}/steps/{step}')
def complete(case:str,step:int,u=Depends(user)):
    if not 1<=step<=14: raise HTTPException(400,'Invalid step')
    with s.db() as c:
        d=snapshot(c,case,u)
        if step>1 and step-1 not in d['completed']: raise HTTPException(409,'Complete the previous investigation stage first')
        requirements={2:'incident',3:'question',4:'hypothesis',5:'source',10:'finding',12:'gap',13:'report_note',14:'review'}
        if step in requirements and not any(x['kind']==requirements[step] for x in d['entries']): raise HTTPException(409,f'Record the required {requirements[step]} before completing this stage')
        if step==6 and not d['evidence']: raise HTTPException(409,'Preserve at least one evidence file first')
        if step==7 and (not d['evidence'] or any(x['status'] in ('queued','processing') for x in d['evidence'])): raise HTTPException(409,'Wait for examination to finish or record the limitations')
        c.execute('INSERT OR IGNORE INTO completed VALUES(?,?,?)',(case,step,s.now()));s.audit(c,case,u['username'],'stage completed',s.STEPS[step-1]);
        if step==14: c.execute("UPDATE cases SET status='submitted' WHERE id=?",(case,))
    return {'ok':True}

@app.get('/api/cases/{case}/report')
def report(case:str,u=Depends(user)):
    from io import BytesIO
    from xml.sax.saxutils import escape
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    with s.db() as c:
        d=snapshot(c,case,u);s.audit(c,case,u['username'],'report exported','PDF')
    styles=getSampleStyleSheet();story=[]
    def heading(text):story.append(Paragraph(escape(text),styles['Heading2']))
    def para(text):story.append(Paragraph(escape(str(text)).replace('\n','<br/>'),styles['BodyText']));story.append(Spacer(1,5))
    story.append(Paragraph('Mr. Sherlock — Investigation report',styles['Title']));para(f"{d['title']} | {d['id']} | {d['status']}");para(d['description']);para(f"Investigator: {d['investigator']}")
    heading('Evidence inventory and integrity')
    for e in d['evidence']: para(f"{e['filename']} · {e['id']} · SHA-256 {e['sha256']} · {e['status']}. {e['details']}")
    heading('Investigation records')
    for x in d['entries']: para(f"{x['kind'].upper()} [{x['status']}]: {x['text']} | observation references: {', '.join(x['refs']) or 'none'}")
    heading('Source observations and model interpretations')
    for o in d['observations']: para(f"[{o['kind']}] {o['filename']}, {o['locator']}, observation {o['id']}: {o['text']}")
    heading('Correlations and discrepancies')
    for r in d['relations']: para(f"{r['kind']} [{r['status']}] {r['reason']} | {r['left_id']} / {r['right_id']}")
    heading('Recorded temporal references')
    for t in d['timeline']: para(f"{t['timestamp']} · {t['observation_id']} · {t['status']}")
    heading('Limitations');para('AI interpretations and candidate relationships are not verified findings. Recorded date strings may not represent actual event times. Partial examinations cannot establish absence of events. Investigator review is required.');para(f"Audit-chain consistent: {d['audit_valid']} (not independent proof of authenticity).")
    out=BytesIO();SimpleDocTemplate(out,title='Investigation report').build(story)
    return Response(out.getvalue(),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="investigation-report.pdf"'})

@app.get('/api/cases/{case}/export')
def export(case:str,u=Depends(user)):
    with s.db() as c: d=snapshot(c,case,u);s.audit(c,case,u['username'],'case metadata exported','JSON')
    return JSONResponse(d,headers={'Content-Disposition':'attachment; filename="case-record.json"'})

@app.get('/research/{path:path}')
def research(path:str,u=Depends(user)):
    name=path or 'index.html';root=RESEARCH if name in ('index.html','app.js','style.css') else research_data_root()
    target=(root/name).resolve()
    if not target.is_relative_to(root) or not target.is_file(): raise HTTPException(404,'Research artifact unavailable in this deployment')
    if name not in ('index.html','app.js','style.css','research-data.json') and not name.startswith(('archive/','figures/')):raise HTTPException(404,'Research artifact unavailable')
    if name.startswith('archive/') and target.suffix.lower() in ('.html','.svg','.js','.ipynb','.py','.ps1'):return FileResponse(target,filename=target.name,media_type='application/octet-stream')
    res=FileResponse(target);res.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'";return res

@app.post('/api/research/import')
async def import_research(file:UploadFile=File(...),u=Depends(user)):
    """Import only the prior research package's data/assets, not its executable source."""
    if (IMPORTED/'research-data.json').exists() or (RESEARCH/'research-data.json').exists():raise HTTPException(409,'A research archive is already available')
    with tempfile.TemporaryDirectory(dir=s.ROOT) as temp:
        root=Path(temp);archive=root/'upload.zip';size=0
        with archive.open('wb') as out:
            while block:=await file.read(1024*1024):
                size+=len(block)
                if size>RESEARCH_LIMIT:raise HTTPException(413,'Research package exceeds the configured 180 MiB limit')
                out.write(block)
        stage=root/'site';stage.mkdir()
        try:
            with zipfile.ZipFile(archive) as z:
                if len(z.infolist())>2000 or sum(m.file_size for m in z.infolist())>350*1024**2:raise ValueError('Research package exceeds safe expansion limits')
                names=[m.filename for m in z.infolist() if m.filename.endswith('/site/research-data.json') or m.filename=='site/research-data.json']
                if len(names)!=1:raise ValueError('Expected one Portal B site/research-data.json')
                prefix=names[0][:-len('research-data.json')]
                for m in z.infolist():
                    if m.is_dir() or not m.filename.startswith(prefix):continue
                    rel=m.filename[len(prefix):]
                    if rel!='research-data.json' and not rel.startswith(('archive/','figures/')):continue
                    p=(stage/rel).resolve()
                    if not p.is_relative_to(stage):raise ValueError('Unsafe archive path')
                    p.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(m) as src,p.open('xb') as out:shutil.copyfileobj(src,out)
            data=json.loads((stage/'research-data.json').read_text(encoding='utf-8'))
            if len(data['metrics'])!=11 or len(data['figures'])!=14:raise ValueError('Unexpected research catalog')
            for item in data['catalog']:
                rel=urllib.parse.unquote(item['path']);p=(stage/rel).resolve()
                if not rel.startswith('archive/') or not p.is_relative_to(stage) or not p.is_file() or p.stat().st_size!=item['bytes']:raise ValueError('Missing or invalid catalog artifact')
                with p.open('rb') as src:
                    if hashlib.file_digest(src,'sha256').hexdigest()!=item['sha256']:raise ValueError('Catalog checksum mismatch')
            for f in data['figures']:
                for key in ('png','svg'):
                    p=(stage/f[key]).resolve()
                    if not f[key].startswith('figures/') or not p.is_relative_to(stage) or not p.is_file():raise ValueError('Invalid figure path')
            for key in ('paper','paper_source'):
                p=(stage/data[key]).resolve()
                if not data[key].startswith('archive/') or not p.is_relative_to(stage) or not p.is_file():raise ValueError('Invalid manuscript path')
            if IMPORTED.exists():raise ValueError('Research import directory already exists')
            stage.replace(IMPORTED)
        except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile) as exc:raise HTTPException(400,f'Archive rejected: {str(exc)[:200]}')
    return {'ok':True,'files':len(data['catalog'])}

@app.get('/{path:path}')
def frontend(path:str):
    if path.startswith(('api/','research/')): raise HTTPException(404,'Not found')
    target=(DIST/path).resolve()
    if target.is_relative_to(DIST) and target.is_file(): return FileResponse(target)
    if (DIST/'index.html').is_file(): return FileResponse(DIST/'index.html')
    return HTMLResponse('<h1>Mr. Sherlock</h1><p>Frontend has not been built. Run npm run build in frontend.</p>',503)
