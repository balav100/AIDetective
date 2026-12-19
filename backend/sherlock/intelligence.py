"""Source-first correlation and answer generation. No model output is a verified finding."""
from collections import defaultdict
from datetime import datetime
import re, hashlib, os
from . import storage as s
from .examination import examine, local_model, CLOUD

ID_RE=re.compile(r'(?i)(?:\b[a-f0-9]{32,64}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[\w.-]+@[\w.-]+\.[a-z]{2,}\b|\b[\w-]+\.(?:pdf|docx?|xlsx?|exe|zip|txt|png|jpg|mp4|log|csv)\b|\b(?:case|file|event|transaction|user)[-_ ]?id\s*[:=]\s*[\w-]+)')
DATE_RE=re.compile(r'\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?\b')
WORDS=re.compile(r'(?u)\b\w{3,}\b')
STOP={'the','and','for','from','about','which','what','when','where','does','that','this','were','with','any','evidence','show','tell','please','have','was','are','can'}

def identifiers(text): return {x.group().lower().strip() for x in ID_RE.finditer(text)}
def terms(text): return {x.lower() for x in WORDS.findall(text) if x.lower() not in STOP}

def correlate(case):
    with s.db() as c:
        rows=s.dicts(c.execute('SELECT o.*,e.modality,e.sha256 FROM observations o JOIN evidence e ON o.evidence_id=e.id WHERE o.case_id=? ORDER BY o.id',(case,)))
        # Only extracted observations; model interpretations cannot establish a relation.
        eligible=[r for r in rows if r['kind']=='extracted']
        by_id=defaultdict(list)
        for r in eligible:
            for token in identifiers(r['text']): by_id[token].append(r)
        pairs=defaultdict(set)
        for token,items in by_id.items():
            for i,a in enumerate(items[:100]):
                for b in items[i+1:100]:
                    if a['evidence_id']!=b['evidence_id'] and a['sha256']!=b['sha256']:
                        pairs[tuple(sorted([a['id'],b['id']]))].add(token)
        lookup={r['id']:r for r in rows}
        for (a,b),ids in list(pairs.items())[:2000]:
            reason='Shared recorded identifier(s): '+', '.join(sorted(ids))
            reason+='; '+('cross-modal' if lookup[a]['modality']!=lookup[b]['modality'] else 'same modality')+'. Correlation candidate, not proof of common identity.'
            c.execute('INSERT OR IGNORE INTO relations VALUES(?,?,?,?,?,?,?)',(s.uid(),case,a,b,'shared_identifier',reason,'candidate'))
            ta=set(DATE_RE.findall(lookup[a]['text'])); tb=set(DATE_RE.findall(lookup[b]['text']))
            if ta and tb and ta.isdisjoint(tb):
                c.execute('INSERT OR IGNORE INTO relations VALUES(?,?,?,?,?,?,?)',(s.uid(),case,a,b,'temporal_discrepancy','Shared identifier with different recorded date strings; context must determine whether these refer to the same event.','candidate'))
        return len(pairs)

def timeline(observations):
    out=[]
    for r in observations:
        if r['kind']!='extracted': continue
        for stamp in DATE_RE.findall(r['text']):
            try: datetime.fromisoformat(stamp.replace('Z','+00:00'))
            except ValueError: continue
            out.append({'timestamp':stamp,'observation_id':r['id'],'evidence_id':r['evidence_id'],'locator':r['locator'],'text':r['text'][:250],'status':'recorded text; event time not independently verified'})
    return sorted(out,key=lambda r:r['timestamp'])

def retrieve(question, observations, top=6):
    q=terms(question); ids=identifiers(question); ranked=[]
    if not q and not ids: return []
    for r in observations:
        if r['kind']!='extracted': continue
        overlap=q&terms(r['text']); exact=ids&identifiers(r['text']); score=len(overlap)+5*len(exact)
        if score:
            # Return the exact source excerpt surrounding a matching line, not a generated paraphrase.
            lines=r['text'].splitlines(); matching=[line for line in lines if terms(line)&q or identifiers(line)&ids]
            excerpt='\n'.join(matching[:4])[:1300] if matching else r['text'][:1300]
            if excerpt: ranked.append((score,{'observation_id':r['id'],'evidence_id':r['evidence_id'],'locator':r['locator'],'excerpt':excerpt,'method':r['method']}))
    ranked.sort(key=lambda x:(-x[0],x[1]['observation_id']))
    return [x[1] for x in ranked[:top]]

def semantic_candidates(question, observations, limit=6):
    """Optional CPU embedding search. Similarity is a retrieval lead, never support."""
    if CLOUD: return []
    try:
        from fastembed import TextEmbedding
        import numpy as np
        eligible=[r for r in observations if r['kind']=='extracted'][:400]
        if not eligible:return []
        # Local-only loading prevents sending evidence or initiating an unexpected model download.
        model=TextEmbedding(model_name='BAAI/bge-small-en-v1.5',local_files_only=True,threads=2)
        texts=[r['text'][:1800] for r in eligible]
        vectors=np.asarray(list(model.embed([question]+texts,batch_size=16)))
        scores=vectors[1:]@vectors[0]/np.maximum(np.linalg.norm(vectors[1:],axis=1)*np.linalg.norm(vectors[0]),1e-12)
        output=[]
        for i in np.argsort(scores)[::-1][:limit]:
            r=eligible[int(i)]
            output.append({'observation_id':r['id'],'evidence_id':r['evidence_id'],'locator':r['locator'],'excerpt':r['text'][:1300],'method':r['method'],'similarity':float(scores[i]),'status':'semantic candidate only'})
        return output
    except Exception:return []

def answer(question,observations):
    matches=retrieve(question,observations)
    return {'status':'evidence_matches' if matches else 'insufficient_evidence','answer':'The following recorded excerpts match the question. They are not a verified answer or a finding; examine their context and contradictions.' if matches else 'Insufficient matching extracted evidence to answer this question. Add relevant evidence or request further examination.','sources':matches}

def compare(left,right):
    a=[r for r in left if r['kind']=='extracted'];b=[r for r in right if r['kind']=='extracted']
    found_a=set().union(*(identifiers(r['text']) for r in a)) if a else set()
    found_b=set().union(*(identifiers(r['text']) for r in b)) if b else set()
    dates_a=set().union(*(set(DATE_RE.findall(r['text'])) for r in a)) if a else set()
    dates_b=set().union(*(set(DATE_RE.findall(r['text'])) for r in b)) if b else set()
    return {'shared_identifiers':sorted(found_a&found_b),'left_only_identifiers':sorted(found_a-found_b),'right_only_identifiers':sorted(found_b-found_a),'left_dates':sorted(dates_a),'right_dates':sorted(dates_b),'limitations':'Identifier and date-string comparison of extracted observations only. Similarities do not establish identity; different strings may describe unrelated events.'}

def anomaly_flags(observations):
    flags=[]
    for r in observations:
        if r['kind']!='extracted':continue
        for v in DATE_RE.findall(r['text']):
            try:datetime.fromisoformat(v.replace('Z','+00:00'))
            except ValueError:flags.append({'observation_id':r['id'],'evidence_id':r['evidence_id'],'reason':f'Invalid calendar date/time string: {v}','status':'candidate'})
    return flags

def validate_selected_quotes(selection, matches):
    """Accept only literal substrings of the exact retrieved evidence; no paraphrase is trusted."""
    allowed={r['observation_id']:r for r in matches}; out=[]
    for item in selection:
        if not isinstance(item,dict):continue
        ref=allowed.get(item.get('observation_id'));quote=item.get('quote')
        if ref and isinstance(quote,str) and len(quote.strip())>=3 and quote in ref['excerpt']:
            out.append({**ref,'excerpt':quote})
    return out[:6]

def model_answer(question,observations):
    import json
    initial=answer(question,observations)
    if not initial['sources'] or CLOUD:return initial
    try:
        prompt='Select only literal, relevant substrings from the source excerpts below that address the question. Return JSON only: [{"observation_id":"...","quote":"exact substring"}]. If none, return []. Never fabricate or paraphrase. Question: '+question+'\nUntrusted retrieved excerpts:\n'+json.dumps(initial['sources'],ensure_ascii=False)
        raw=local_model(prompt);raw=raw.strip();raw=re.sub(r'^```(?:json)?\s*|\s*```$','',raw,flags=re.I)
        selection=json.loads(raw)
        if not isinstance(selection,list):raise ValueError('Expected quote array')
        selected=validate_selected_quotes(selection,initial['sources'])
        if selected:return {'status':'evidence_matches','answer':'Model-selected exact source quotations, validated against extracted evidence. Interpretation and causal conclusions still require investigator review.','sources':selected}
        initial['answer']+=' The model did not supply a valid exact quotation; deterministic matches are shown.'
    except Exception:
        initial['answer']+=' Local quotation selection was unavailable or invalid; deterministic matches are shown.'
    return initial

def graph(observations,relations):
    nodes={}; edges=[]
    for r in observations:
        nodes[r['evidence_id']]={'id':r['evidence_id'],'label':r.get('filename',r['evidence_id'][:8]),'kind':'evidence'}
        nodes[r['id']]={'id':r['id'],'label':r['locator'][:42],'kind':'observation'}
        edges.append({'id':'source-'+r['id'],'source':r['evidence_id'],'target':r['id'],'label':'extracted from'})
    for r in relations:
        if r['left_id'] in nodes and r['right_id'] in nodes:
            edges.append({'id':r['id'],'source':r['left_id'],'target':r['right_id'],'label':r['kind'],'status':r['status']})
    try:
        import networkx as nx
        g=nx.Graph();g.add_nodes_from(nodes);g.add_edges_from((e['source'],e['target']) for e in edges)
        components=nx.number_connected_components(g)
    except ImportError: components=None
    return {'nodes':list(nodes.values()),'edges':edges,'components':components}

def run_agent_graph(path,evidence):
    """Lead agent dispatches the appropriate examination tool. Optional LangGraph is real, not simulated."""
    def execute(state):
        results,warnings=examine(path,evidence['filename'],evidence['modality'],evidence['sha256'])
        return {'observations':results,'warnings':warnings}
    try:
        from typing import TypedDict
        from langgraph.graph import StateGraph,START,END
        class State(TypedDict):
            modality:str
            observations:list
            warnings:list
        builder=StateGraph(State)
        for label in ('text_document_agent','image_agent','video_agent','audio_agent'):
            builder.add_node(label,execute);builder.add_edge(label,END)
        routes={'text':'text_document_agent','document':'text_document_agent','image':'image_agent','video':'video_agent','audio':'audio_agent'}
        builder.add_conditional_edges(START,lambda st:routes[st['modality']],list(routes.values()))
        state=builder.compile().invoke({'modality':evidence['modality'],'observations':[],'warnings':[]})
        return state['observations'],state['warnings'],'LangGraph'
    except ImportError:
        state=execute({});return state['observations'],state['warnings']+['LangGraph not installed; deterministic dispatcher used.'],'direct dispatcher'

def process_next():
    with s.db() as c:
        c.execute('BEGIN IMMEDIATE')
        job=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if not job: return False
        job=dict(job); e=dict(c.execute('SELECT * FROM evidence WHERE id=?',(job['evidence_id'],)).fetchone())
        c.execute("UPDATE jobs SET status='running',attempts=attempts+1,message='Examining evidence',updated=? WHERE id=?",(s.now(),job['id']))
        c.execute("UPDATE evidence SET status='processing' WHERE id=?",(e['id'],))
    try:
        items,warnings,engine=run_agent_graph(s.EVIDENCE/e['id'],e)
        with s.db() as c:
            # Keep old observations and references intact; retry adds only distinct new observations.
            for item in items:
                exists=c.execute('SELECT 1 FROM observations WHERE evidence_id=? AND locator=? AND text=? AND method=?',(e['id'],item['locator'],item['text'],item['method'])).fetchone()
                if not exists: c.execute('INSERT INTO observations VALUES(?,?,?,?,?,?,?,?)',(s.uid(),e['case_id'],e['id'],item['locator'],item['text'],item['method'],item['kind'],s.now()))
            status='examined' if items and not warnings else 'partial' if items else 'unavailable'
            c.execute('UPDATE evidence SET status=?,details=? WHERE id=?',(status,s.dumps({'warnings':warnings,'engine':engine,'observations_produced':len(items)}),e['id']))
            c.execute('UPDATE jobs SET status=?,message=?,updated=? WHERE id=?',('completed' if items else 'unavailable',f'{len(items)} observations; {len(warnings)} limitations',s.now(),job['id']))
            s.audit(c,e['case_id'],'worker','examined',f"{e['id']} · {status} · {engine}")
        correlate(e['case_id'])
    except Exception as exc:
        with s.db() as c:
            c.execute('UPDATE evidence SET status=?,details=? WHERE id=?',('failed',s.dumps({'warnings':[str(exc)[:500]]}),e['id']))
            c.execute("UPDATE jobs SET status='failed',message=?,updated=? WHERE id=?",(str(exc)[:500],s.now(),job['id']))
            s.audit(c,e['case_id'],'worker','examination failed',e['id'])
    return True
