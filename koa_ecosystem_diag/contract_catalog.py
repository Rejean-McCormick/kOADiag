"""A11: observe a C0 catalogue of owner references; never adopt or qualify a contract.

Raw hashes for normative artefacts. No code imports from owner checkouts, no network.
The catalog is a baseline, not an exhaustive contract-discovery guarantee.
"""
from __future__ import annotations
import hashlib, json, re, uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from .version_inventory import REGISTRY, _registry, _read, _safe
from .alignment_operations import _plain
from .alignment_history import list_runs, load_run
from .alignment_qualification import private_base

FORMAT='koa.contract-registry.v1'
REPORT='koa.contract-observation.v1'
HEX=re.compile(r'[a-f0-9]{64}\Z')
TOKEN=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,249}\Z')
RID=re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z')
FAMILIES={'INTERNAL_INTERACTION','EXTERNAL_INTEGRATION','UPSTREAM_PIN','GOVERNANCE_REFERENCE','DOMAIN_SEMANTIC','PLATFORM'}
STATES={'INDEXED','NOT_IN_ACTIVE_INDEX','OBSERVED','LOCAL_DRAFT_OR_PROTOTYPE','DOCUMENTARY_REFERENCE'}
FILE_STATES={'BYTES_MATCH_BASELINE','BYTES_CHANGED','UNAVAILABLE'}
COPY_STATES={'COPY_MATCHES_OWNER','COPY_DIFFERS','PIN_DIFFERS','UNAVAILABLE'}

def require(ok,code='CATALOG_INVALID'):
    if not ok: raise ValueError(code)

def shape(obj,fields): require(isinstance(obj,dict) and set(obj)==set(fields.split()))
def token(s): return isinstance(s,str) and bool(TOKEN.fullmatch(s))
def rid(s): return isinstance(s,str) and bool(RID.fullmatch(s))
def hexhash(s): return isinstance(s,str) and bool(HEX.fullmatch(s))
def relative(s):
    require(token(s) and ':' not in s and '\\' not in s and not s.startswith('/') and all(x not in ('','.','..') for x in s.split('/')))
    require(all(not x.endswith('.') and x.split('.')[0].upper() not in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in s.split('/')))
    return PurePosixPath(s)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            require(k not in d,'DUPLICATE_JSON_KEY');d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)
def file_ref(f, repos, copy=False):
    shape(f,'repo path sha256 of_path pin_manifest' if copy else 'repo path sha256')
    require(rid(f['repo']) and f['repo'] in repos and hexhash(f['sha256'])); relative(f['path'])
    if copy:
        relative(f['of_path'])
        if f['pin_manifest'] is not None: relative(f['pin_manifest'])
def validate_catalog(d,repos):
    shape(d,'format classification coverage qualification contracts owner_catalogs references')
    require(d['format']==FORMAT and d['classification']=='OBSERVED_SNAPSHOT_CANDIDATE' and d['coverage']=='PARTIAL' and d['qualification']=='NOT_EVALUATED')
    require(isinstance(d['contracts'],list) and 0<len(d['contracts'])<=2000)
    seen=set(); files=set(); copies=set()
    for r in d['contracts']:
        shape(r,'id owner family version state files declared_sources declared_targets copies')
        require(token(r['id']) and r['id'] not in seen and r['owner'] in repos and r['family'] in FAMILIES and r['state'] in STATES and (r['version'] is None or token(r['version'])))
        seen.add(r['id']); require(isinstance(r['files'],list) and 0<len(r['files'])<=100 and isinstance(r['copies'],list) and len(r['copies'])<=200)
        own={}
        for f in r['files']:
            file_ref(f,repos); key=(f['repo'],f['path'].casefold()); require(f['repo']==r['owner'] and key not in files); files.add(key);own[f['path']]=f['sha256']
        for f in r['copies']:
            file_ref(f,repos,True); key=(f['repo'],f['path'].casefold());require(key not in copies and f['of_path'] in own and f['sha256']==own[f['of_path']]);copies.add(key)
        for k in ('declared_sources','declared_targets'):
            require(isinstance(r[k],list) and len(r[k])<=100 and all(token(s) for s in r[k]))
    require(not copies.intersection(files))
    for k in ('owner_catalogs','references'):
        require(isinstance(d[k],list) and len(d[k])<=100)
        for f in d[k]:file_ref(f,repos)
    return d

def observe(root, *, linked_run=None, registry=None):
    root=Path(root).resolve(strict=True); folder=Path(registry).absolute() if registry else root/REGISTRY
    entries,sources=_registry(root,folder); repos={rid:root/p for rid,_,p in entries}
    raw=_read(root,folder/'contract-registry.v1.json',4_000_000); cat=validate_catalog(parse(raw),repos)
    cache={}
    def get(repo,path):
        key=(repo,path)
        if key not in cache:
            try: cache[key]=_read(root,_safe(root,repos[repo]/Path(*relative(path).parts)),2_000_000)
            except (OSError,ValueError):cache[key]=None
        return cache[key]
    def observed(f):
        b=get(f['repo'],f['path']); actual=sha(b) if b is not None else None
        return {'repo':f['repo'],'path':f['path'],'expected_sha256':f['sha256'],'actual_sha256':actual,'status':'UNAVAILABLE' if actual is None else 'BYTES_MATCH_BASELINE' if actual==f['sha256'] else 'BYTES_CHANGED'}
    rows=[]
    for c in cat['contracts']:
        files=[observed(f) for f in c['files']]; bypath={f['path']:f['actual_sha256'] for f in files}; copies=[]
        for f in c['copies']:
            copy=observed(f); actual=copy['actual_sha256']; owner=bypath[f['of_path']]; pin=None
            if f['pin_manifest'] is not None:
                try:
                    manifest=parse(get(f['repo'],f['pin_manifest'])); base=PurePosixPath(f['pin_manifest']).parent
                    require(manifest['algorithm']=='sha256'); pin=manifest['files'][str(PurePosixPath(f['path']).relative_to(base))];require(hexhash(pin))
                except (ValueError,TypeError,KeyError,AttributeError):pin=None
            state='UNAVAILABLE' if not actual or not owner or (f['pin_manifest'] and not pin) else 'PIN_DIFFERS' if pin and (pin!=actual or pin!=owner) else 'COPY_DIFFERS' if actual!=owner else 'COPY_MATCHES_OWNER'
            copies.append({**copy,'of_path':f['of_path'],'pin_manifest':f['pin_manifest'],'pin_sha256':pin,'copy_status':state})
        rows.append({k:c[k] for k in ('id','owner','family','version','state','declared_sources','declared_targets')}|{'files':files,'copies':copies})
    references=[observed(f) for k in ('owner_catalogs','references') for f in cat[k]]
    # Detect changes between the two reads; never describe an unstable collection as complete.
    for (repo,path),b in cache.items():
        try: again=_read(root,repos[repo]/Path(*relative(path).parts),2_000_000)
        except (OSError,ValueError): again=None
        require(again==b,'CONTRACT_INPUT_CHANGED')
    require(_read(root,folder/'contract-registry.v1.json',4_000_000)==raw,'CATALOG_CHANGED')
    for s in sources: require(sha(_read(root,root/s['locator']))==s['sha256'],'REGISTRY_CHANGED')
    flows=[]
    if linked_run is not None:
        from .alignment_history import RUN
        require(isinstance(linked_run,str) and RUN.fullmatch(linked_run))
        _,analysis=load_run(private_base(root)/linked_run)
        if analysis:
            for f in analysis[2]['historical_flows']:
                # No free-text historical comments, routes or raw contract names leave DIAG.
                flows.append({k:f[k] for k in ('boundary_key','source','target','review','required','source_sha256')})
    now=datetime.now(timezone.utc); return {'format':REPORT,'classification':'PRIVATE','coverage':'PARTIAL','qualification':'NOT_EVALUATED','scope':hashlib.sha256(__import__('os').path.normcase(str(root)).encode()).hexdigest(),'run_id':now.strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:12],'as_of':now.isoformat(),'linked_inventory_run':linked_run,'catalog_sha256':sha(raw),'contracts':rows,'references':references,'historical_flows':flows}

def summary(data):
    return {'contracts':len(data['contracts']),'families':dict(Counter(x['family'] for x in data['contracts'])),'files':dict(Counter(f['status'] for c in data['contracts'] for f in c['files'])),'copies':dict(Counter(f['copy_status'] for c in data['contracts'] for f in c['copies'])),'references':dict(Counter(f['status'] for f in data['references'])),'historical_flows':dict(Counter(f['review'] for f in data['historical_flows'])),'unresolved_flows':sum(not f['source'] or not f['target'] for f in data['historical_flows']),'qualification':'NOT_EVALUATED'}

def latest_inventory(root):
    runs=list_runs(private_base(root))
    if not runs:return None
    result,analysis=load_run(runs[0]); return result[0]['run_id'] if analysis else None

def review_dossier(data):
    """Action candidates, not approvals. Distinguish normative edits from copy drift."""
    rows=[]
    for c in data['contracts']:
        problems=[f['path'] for f in c['files'] if f['status']!='BYTES_MATCH_BASELINE']+[f['path'] for f in c['copies'] if f['copy_status']!='COPY_MATCHES_OWNER']
        if problems: rows.append({'owner':c['owner'],'contract':c['id'],'review':'REQUIRED','paths':problems,'action':'Review owner revision and consumer pins; obtain native positive/negative evidence; do not auto-upgrade.'})
    return rows
