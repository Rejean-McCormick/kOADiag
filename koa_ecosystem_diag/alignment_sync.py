"""A9 private opt-in synchronization. Archived observations are the durable queue."""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
from .alignment_trusted_code import verified_bytes, BOOTSTRAP
from .alignment_analysis import digest, sha
from .alignment_history import list_runs, load_run
from .alignment_qualification import private_base, _checked
from .alignment_operations import _plain

IMPORT_SHA='4d97966a1f907da360f56f6a9019a247d9fb68a056aea309403e898e83256d85'
VER=re.compile(r'[A-Za-z0-9][A-Za-z0-9.+_!-]{0,127}\Z')

def scope_id(root): return hashlib.sha256(os.path.normcase(str(Path(root).resolve())).encode()).hexdigest()
def settings(root):
    p=_plain(private_base(root)/'audit-sync.json')
    if not p.exists(): return {'enabled':False,'audit_root':None}
    d=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(d,dict) or set(d)!={'enabled','audit_root'} or type(d['enabled']) is not bool or (d['enabled'] and (not isinstance(d['audit_root'],str) or not Path(d['audit_root']).is_absolute())): raise ValueError('SYNC_SETTINGS_INVALID')
    return d

def atomic(path,obj):
    path=_plain(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,n=tempfile.mkstemp(prefix='.sync-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=True,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(n,path)
    finally: Path(n).unlink(missing_ok=True)

def check_importer(audit_root):
    script=_plain(Path(audit_root)/'koa_audit'/'alignment_observatory.py')
    if not script.is_file() or script.stat().st_size>100000: raise ValueError('AUDIT_V2_IMPORTER_NOT_APPROVED')
    try: verified_bytes(script.read_bytes(),IMPORT_SHA)
    except ValueError: raise ValueError('AUDIT_V2_IMPORTER_NOT_APPROVED') from None
    return script

def configure(root,audit_root=None):
    if audit_root is not None: check_importer(audit_root)
    d={'enabled':audit_root is not None,'audit_root':str(Path(audit_root).absolute()) if audit_root else None}; atomic(private_base(root)/'audit-sync.json',d); return d

def projection(root,result,analysis):
    inv,details,deps,report,extra=_checked(result,analysis)
    rows={r['repo_id']:r for r in details['repositories']}; versions={}; repo_of={c['id']:c['repo_id'] for c in inv['components']}
    for c in inv['components']:
        local=c['positions']['local'] or {}; v=local.get('version')
        if isinstance(v,str) and VER.fullmatch(v): versions.setdefault(c['repo_id'],set()).add(v)
    repositories=[]
    for c in sorted(inv['components'],key=lambda c:c['repo_id']):
        if c['component_kind']!='repository': continue
        rid=c['repo_id']; git=rows[rid]['git']
        repositories.append({'repo_id':rid,'scope':c['scope'],'versions':sorted(versions.get(rid,[])),'revision':git.get('revision'),'tracking_revision':git.get('tracking_revision'),'dirty':c['dirty'],'coverage':c['coverage'],'status':extra['repository_status'].get(rid,'UNKNOWN'),'changed':rid in extra['changes'],'impact':rid in extra['potential_impacts'],'candidate':rid in extra['candidate_discrepancies']})
    statuses={r['edge_id']:r['status'] for r in report['results']}; edges=Counter((repo_of[e['consumer']],repo_of[e['provider']],statuses[e['edge_id']]) for e in deps['edges'])
    return {'format':'koa.alignment.private-observatory.v2','scope':scope_id(root),'run_id':inv['run_id'],'as_of':inv['as_of'],'reference_run_id':extra['reference_run_id'],'inventory_sha256':digest(inv),'report_sha256':digest(report),'classification':'PRIVATE','qualification':'NOT_EVALUATED','coverage':'PARTIAL','repositories':repositories,'edges':[{'consumer':c,'provider':p,'status':s,'count':n} for (c,p,s),n in sorted(edges.items())]}

def canonical(d): return (json.dumps(d,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode()
def send(root,audit_root,projection_data, *, command="import"):
    if command not in ("import","contracts-import","discovery-import","qualification-import"): raise ValueError("UNKNOWN_IMPORT_COMMAND")
    script=check_importer(audit_root); b=private_base(root); b.mkdir(parents=True,exist_ok=True)
    fd,n=tempfile.mkstemp(prefix='.a9-transfer-',suffix='.json',dir=b)
    try:
        with os.fdopen(fd,'wb') as f: f.write(canonical(projection_data))
        bootstrap=BOOTSTRAP
        executable=sys.executable; kw={}
        if sys.platform=='win32':
            kw['creationflags']=subprocess.CREATE_NO_WINDOW
            if Path(executable).name.lower()=='pythonw.exe': executable=str(Path(executable).with_name('python.exe'))
        p=subprocess.run([executable,'-I','-c',bootstrap,str(script),IMPORT_SHA,command,"--input",n],cwd=str(Path(audit_root)),stdin=subprocess.DEVNULL,capture_output=True,timeout=60,**kw)
        if p.returncode!=0 or len(p.stdout)>100000: raise ValueError('AUDIT_V2_IMPORT_FAILED')
        response=json.loads(p.stdout); expected=sha(canonical(projection_data))
        if response.get('state') not in ('IMPORTED','ALREADY_IMPORTED') or response.get('run_id')!=projection_data['run_id'] or response.get('sha256')!=expected: raise ValueError('AUDIT_V2_ACK_INVALID')
        return response
    finally: Path(n).unlink(missing_ok=True)

def sync(root,limit=5):
    """Retry unacknowledged archives; local ack only after importer success. No source changes."""
    config=settings(root)
    if not config['enabled']: return {'sent':0,'pending':0,'errors':0,'disabled':True}
    audit_root=config['audit_root']; check_importer(audit_root); b=private_base(root); receipts=_plain(b/'audit-sync-receipts'); receipts.mkdir(parents=True,exist_ok=True)
    pending=[]; errors=0; sent=0; skipped=0; problems=[]; last_import=None
    cursor_path=_plain(b/'audit-sync-cursor.json')
    cursor=None
    if cursor_path.exists():
        try: cursor=json.loads(cursor_path.read_text(encoding='utf-8')).get('last')
        except (OSError,ValueError,AttributeError): pass
    for run in reversed(list_runs(b)):
        ack=_plain(receipts/(run.name+'.json'))
        if ack.exists():
            try:
                a=json.loads(ack.read_text(encoding='utf-8')); dest=_plain(Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share')/'kOA-GitHub-Audit'/'alignment-observatory'/'records'/scope_id(root)/(run.name+'.json'))
                if a.get('run_id')==run.name and a.get('sha256') and dest.is_file():
                    r=json.loads(dest.read_text(encoding='utf-8'))
                    if r.get('sha256')==a['sha256']==sha(canonical(r['data'])): continue
            except (OSError,ValueError,KeyError,TypeError): pass
        # A1-only archives lack the analysis needed for this contract.
        try:
            sums=json.loads(_plain(run/'SHA256SUMS.json').read_text(encoding='utf-8'))
            if set(sums)=={'inventory.json','observation-details.json'}:
                skipped+=1; continue
        except (OSError,ValueError,TypeError): pass
        pending.append(run)
    pending.sort(key=lambda p:p.name)
    if isinstance(cursor,str): pending=[p for p in pending if p.name>cursor]+[p for p in pending if p.name<=cursor]
    for run in pending[:limit]:
        # Recheck authorization before every item, including after disabling.
        if settings(root)!=config: break
        try:
            result,analysis=load_run(run)
            if analysis is None: skipped+=1; continue
            data=projection(root,result,analysis); response=send(root,audit_root,data); atomic(receipts/(run.name+'.json'),response); sent+=1; last_import=run.name
        except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError) as exc:
            errors+=1; code=str(exc) if isinstance(exc,ValueError) and re.fullmatch(r'[A-Z0-9_]{1,100}',str(exc)) else type(exc).__name__; problems.append({'run_id':run.name,'reason':code})
        finally: atomic(cursor_path,{'last':run.name})
    return {'sent':sent,'pending':len(pending)-sent,'errors':errors,'legacy_skipped':skipped,'disabled':False,'last_import':last_import,'problems':problems}
