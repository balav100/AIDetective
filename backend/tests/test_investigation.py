"""Application unit/integration fixtures, not research data or experimental results."""
import os, sys, time, tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
_tmp=tempfile.TemporaryDirectory()
os.environ['SHERLOCK_DATA']=_tmp.name
os.environ['SHERLOCK_DISABLE_AI']='1'
os.environ['SHERLOCK_PROFILE']='local'
from fastapi.testclient import TestClient
from sherlock.api import app
from sherlock import storage as s, intelligence as intel

def test_lifecycle():
    with TestClient(app) as client:
        assert client.get('/api/cases').status_code==401
        r=client.post('/api/auth/setup',json={'username':'tester','password':'correct horse battery staple'})
        assert r.status_code==200,r.text
        assert client.post('/api/auth/setup',json={'username':'another','password':'correct horse battery staple'}).status_code==409
        r=client.post('/api/cases',json={'title':'Software test fixture','description':'Application validation only','investigator':'Tester'});assert r.status_code==201,r.text
        case=r.json()['id']; base='/api/cases/'+case
        assert client.post(base+'/steps/4').status_code==409
        for stage,kind in [(2,'incident'),(3,'question'),(4,'hypothesis'),(5,'source')]:
            assert client.post(base+'/entries',json={'kind':kind,'text':'Test fixture entry'}).status_code==201
            assert client.post(base+f'/steps/{stage}').status_code==200
        first=b'File-ID: case-test-01\nFilename: sample.txt\nRecorded date: 2024-01-01\n'
        second=b'File-ID: case-test-01\nFilename: sample.txt\nRecorded date: 2024-02-01\n'
        for i,content in enumerate((first,second)):
            r=client.post(base+'/evidence',files={'file':(f'fixture{i}.txt',content,'text/plain')},data={'source':'Explicit application test fixture'});assert r.status_code==201,r.text
        assert client.post(base+'/evidence',files={'file':('duplicate.txt',first,'text/plain')}).status_code==409
        assert client.post(base+'/steps/6').status_code==200
        stop=time.monotonic()+30
        while time.monotonic()<stop:
            data=client.get(base).json()
            if all(e['status'] not in ('queued','processing') for e in data['evidence']):break
            time.sleep(.2)
        assert len(data['observations'])>=2,data
        assert all(e['status']=='examined' for e in data['evidence']),data['evidence']
        assert client.post(base+'/steps/7').status_code==200
        assert client.post(base+'/correlate').json()['candidate_pairs']>=1
        data=client.get(base).json();assert len(data['relations'])>=2;assert data['audit_valid'];assert len(data['timeline'])>=2
        assert client.post(base+'/ask',json={'question':'sample.txt'}).json()['sources']
        assert client.post(base+'/ask',json={'question':'unrelated_zzzzz'}).json()['status']=='insufficient_evidence'
        assert client.post(base+'/entries',json={'kind':'finding','text':'Bad unsupported finding','status':'verified'}).status_code==400
        assert client.post(base+'/entries',json={'kind':'finding','text':'Reviewed record','status':'verified','refs':['wrong-case-id']}).status_code==400
        assert client.post(base+'/entries',json={'kind':'finding','text':'Reviewed source record','status':'verified','refs':[data['observations'][0]['id']]}).status_code==201
        for stage in (8,9,10,11): assert client.post(base+f'/steps/{stage}').status_code==200
        for step,kind in ((12,'gap'),(13,'report_note'),(14,'review')):
            assert client.post(base+'/entries',json={'kind':kind,'text':'Recorded review or limitation'}).status_code==201
            assert client.post(base+f'/steps/{step}').status_code==200
        assert client.get(base).json()['status']=='submitted'
        pdf=client.get(base+'/report');assert pdf.status_code==200 and pdf.content.startswith(b'%PDF-')
        e=data['evidence'][0]; download=client.get(base+f"/evidence/{e['id']}/download");assert download.status_code==200
        assert client.get('/research/index.html').status_code==200
        with s.db() as c:
            stranger=s.uid();c.execute('INSERT INTO users VALUES(?,?,?,?)',(stranger,'stranger',s.hash_password('long unrelated password'),s.now()))
        assert client.post('/api/auth/logout').status_code==200
        assert client.get(base).status_code==401
        assert client.post('/api/auth/login',json={'username':'stranger','password':'long unrelated password'}).status_code==200
        assert client.get(base).status_code==404

def test_grounding():
    rows=[{'id':'r1','evidence_id':'e1','locator':'line 1','text':'Recorded filename: record.txt','method':'text','kind':'extracted'}, {'id':'r2','evidence_id':'e2','locator':'image','text':'A fictional helicopter is present','method':'vision','kind':'interpretation'}]
    assert intel.answer('helicopter',rows)['status']=='insufficient_evidence'
    assert intel.answer('record.txt',rows)['sources'][0]['excerpt']=='Recorded filename: record.txt'
    matches=intel.retrieve('record.txt',rows)
    assert not intel.validate_selected_quotes([{'observation_id':'r1','quote':'record exists on computer'}],matches)
    assert intel.validate_selected_quotes([{'observation_id':'r1','quote':'record.txt'}],matches)[0]['excerpt']=='record.txt'
    assert not intel.validate_selected_quotes([{'observation_id':'r2','quote':'helicopter'}],matches)

def test_compare_and_anomaly():
    left=[{'id':'a','evidence_id':'actual-a','text':'file-id: x1; recorded date 2026-02-30; report.pdf','kind':'extracted'}]
    right=[{'id':'b','evidence_id':'actual-b','text':'report.pdf; recorded date 2026-03-01','kind':'extracted'}]
    assert 'report.pdf' in intel.compare(left,right)['shared_identifiers']
    assert intel.anomaly_flags(left)[0]['status']=='candidate'
