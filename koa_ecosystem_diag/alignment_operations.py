"""A8 private operational settings and projections; no qualification or owner execution."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
from .alignment_analysis import digest, sha
from .alignment_qualification import (private_base, read_json_file, evaluate, audit_projection,
                                     validate_audit, write_private, _checked)

AUDIT_IMPORT_SHA256='62840642026092c56530600c06e7b899ab58ff87453880d07b62e97534579517'
DEFAULT={'format':'koa.alignment.operations.v1','startup':False,'interval_minutes':0,'proof_watch':None}
INTERVALS=(0,5,15,30,60)


def _plain(path):
    p=Path(path).absolute()
    for q in (p,*p.parents):
        try: info=q.lstat()
        except FileNotFoundError: continue
        if q.is_symlink() or getattr(info,'st_file_attributes',0)&0x400: raise ValueError('OPERATIONS_LINK_REFUSED')
    return p


def check_settings(data):
    if not isinstance(data,dict) or set(data)!=set(DEFAULT) or data['format']!=DEFAULT['format'] or type(data['startup']) is not bool or type(data['interval_minutes']) is not int or data['interval_minutes'] not in INTERVALS: raise ValueError('OPERATIONS_SETTINGS_INVALID')
    p=data['proof_watch']
    if p is not None:
        if not isinstance(p,dict) or set(p)!={'policy','directory','accepted_sha256'} or not all(isinstance(v,str) and 0<len(v)<=4096 for v in p.values()): raise ValueError('PROOF_WATCH_INVALID')
        if len(p['accepted_sha256'])!=64 or any(c not in '0123456789abcdef' for c in p['accepted_sha256']): raise ValueError('PROOF_WATCH_INVALID')
        if not Path(p['policy']).is_absolute() or not Path(p['directory']).is_absolute(): raise ValueError('PROOF_WATCH_INVALID')
    return data


def load_settings(root):
    path=_plain(private_base(root)/'operations.json')
    if not path.exists(): return dict(DEFAULT)
    return check_settings(read_json_file(path)[0])


def save_settings(root,data):
    check_settings(data); base=private_base(root); base.mkdir(parents=True,exist_ok=True)
    target=_plain(base/'operations.json')
    fd,name=tempfile.mkstemp(prefix='.operations-',dir=base)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(name,target)
    finally: Path(name).unlink(missing_ok=True)


def dashboard(result,analysis):
    inv,details,deps,report,extra=_checked(result,analysis)
    ids=[c['repo_id'] for c in inv['components'] if c['component_kind']=='repository']
    statuses=extra['repository_status']; counts=Counter(statuses.get(r,'UNKNOWN') for r in ids)
    # No green inferred from static matches. Changes and impacts are overlapping axes.
    priorities=[]
    for rid in ids:
        status=statuses.get(rid,'UNKNOWN'); candidate=rid in extra['candidate_discrepancies']; changed=rid in extra['changes']; impact=rid in extra['potential_impacts']
        if status in ('MISALIGNED','BLOCKED','REVALIDATE') or candidate or changed or impact:
            rank={'MISALIGNED':0,'BLOCKED':1,'REVALIDATE':2}.get(status,3 if candidate else 4 if changed else 5)
            priorities.append((rank,rid, status if status!='UNKNOWN' else 'CANDIDATE' if candidate else 'CHANGED' if changed else 'IMPACT'))
    return {'run_id':inv['run_id'],'as_of':inv['as_of'],'repositories':len(ids),'statuses':{s:counts[s] for s in ('MISALIGNED','BLOCKED','REVALIDATE','UNKNOWN')},'changed':len(extra['changes']),'impacts':len(extra['potential_impacts']),'candidates':len(extra['candidate_discrepancies']),'priorities':[{'repo_id':r,'status':s} for _,r,s in sorted(priorities)],'qualification':'NOT_EVALUATED'}


def assess_watch(root,result,analysis,watch):
    check_settings({**DEFAULT,'proof_watch':watch})
    if watch is None: raise ValueError('PROOF_WATCH_NOT_CONFIGURED')
    policy,_=read_json_file(_plain(watch['policy']))
    if digest(policy)!=watch['accepted_sha256']: raise ValueError('POLICY_REVIEW_REQUIRED')
    assessment=evaluate(result,analysis,policy,_plain(watch['directory']),accepted_policy_sha256=watch['accepted_sha256'])
    return assessment,write_private(private_base(root),'assessments',assessment)


def audit_import(root,result,analysis,audit_root):
    """Execute only the exact A6 importer supplied previously. Explicit local call."""
    audit_root=_plain(audit_root)
    script=_plain(audit_root/'koa_audit'/'alignment_import.py')
    if not script.is_file() or script.stat().st_size>100_000 or sha(script.read_bytes())!=AUDIT_IMPORT_SHA256: raise ValueError('AUDIT_IMPORTER_NOT_APPROVED')
    projection=validate_audit(audit_projection(result,analysis))
    source=write_private(private_base(root),'audit-candidates',projection)
    # -I isolates imports from checkout and user environment. Verify bytes again
    # inside the process; execute exactly the checked bytes, not a mutable path.
    bootstrap="import sys,hashlib; from pathlib import Path; p=Path(sys.argv[1]); b=p.read_bytes(); sys.exit(3) if hashlib.sha256(b).hexdigest()!=sys.argv[2] else None; sys.argv=[str(p),'import','--input',sys.argv[3]]; exec(compile(b,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})"
    kw={'creationflags':subprocess.CREATE_NO_WINDOW} if sys.platform=='win32' else {}
    if sys.platform=='win32' and Path(sys.executable).name.lower()=='pythonw.exe':
        executable=str(Path(sys.executable).with_name('python.exe'))
    else: executable=sys.executable
    proc=subprocess.run([executable,'-I','-c',bootstrap,str(script),AUDIT_IMPORT_SHA256,str(source)],cwd=str(audit_root),stdin=subprocess.DEVNULL,capture_output=True,timeout=30,check=False,**kw)
    if proc.returncode!=0 or len(proc.stdout)>100_000: raise ValueError('AUDIT_IMPORT_FAILED')
    response=json.loads(proc.stdout)
    if response.get('state') not in ('IMPORTED_CANDIDATE','ALREADY_IMPORTED') or response.get('run_id')!=projection['run_id']: raise ValueError('AUDIT_RESPONSE_INVALID')
    return response


def native_selection(root, assessment):
    """Match declared test IDs and exact C0 owner path; no inferred executable."""
    from . import native_validations as nv
    from .version_inventory import _registry, REGISTRY
    root=Path(root).resolve(strict=True)
    entries,_=_registry(root,root/REGISTRY); paths={rid:rel.as_posix() for rid,_,rel in entries}
    reg=nv.registry(); byid={r['id']:r for r in reg['entries']}; accepted={}; deferred=[]
    for req in assessment['revalidation_plan']:
        tid=req['test_id']; row=byid.get(tid)
        if (req['action']!='OWNER_REVALIDATION_REQUIRED' or not row or row['kind'] not in ('unittest','pytest') or row.get('requires_gf') or 'developpement' not in row['modes'] or paths.get(req['owner'])!=reg['roots'].get(row['owner'])):
            deferred.append({**req,'reason_native':'NO_EXACT_ALLOWED_NATIVE_TEST'}); continue
        entry=accepted.setdefault(tid,{'test_id':tid,'owner':req['owner'],'relative_root':paths[req['owner']],'command':nv.describe(root,tid),'registry_sha256':digest(row),'edges':[]})
        if req['edge_id'] not in entry['edges']: entry['edges'].append(req['edge_id'])
    return {'tests':list(accepted.values()),'deferred':deferred,'qualification':'NOT_EVALUATED'}


def execute_native_selection(root,result,analysis,watch,accepted,*,cancel,notify):
    """Explicit supervised native checks, never turn output into proof receipts."""
    from . import ecosystem_campaign as campaign
    from datetime import datetime, timezone
    import uuid
    assessment,_=assess_watch(root,result,analysis,watch)
    selection=native_selection(root,assessment)
    if digest(selection)!=accepted or not selection['tests']: raise ValueError('NATIVE_SELECTION_REVIEW_REQUIRED')
    tool=Path(__file__).resolve().parents[1]; base=private_base(root); folder=_plain(base/'native-checks'); folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(result[0]['run_id']+'-'+uuid.uuid4().hex[:12]); dest.mkdir()
    steps={s.id:s for s in campaign.plan(tool,'developpement')}; results=[]
    executable=sys.executable
    if sys.platform=='win32' and Path(executable).name.lower()=='pythonw.exe': executable=str(Path(executable).with_name('python.exe'))
    with campaign._execution_lock(tool):
        for i,row in enumerate(selection['tests']):
            if cancel.is_set(): break
            step=steps[row['test_id']]; notify(i,len(selection['tests']),step.id)
            output=campaign._execute_worker(executable,tool,Path(root),dest,step,'developpement','',False,step.timeout,cancel,lambda *_:None)
            results.append({'test_id':step.id,'owner':row['owner'],'result':output})
            notify(i+1,len(selection['tests']),step.id)
    value={'format':'koa.alignment.native-checks-candidate.v1','run_id':result[0]['run_id'],'selection_sha256':accepted,'completed_at':datetime.now(timezone.utc).isoformat(),'cancelled':cancel.is_set(),'results':results,'qualification':'NOT_EVALUATED','limits':['CURRENT_LOCAL_CHECKS_NOT_PINNED_RECEIPTS','OWNER_ATTESTATION_REQUIRED','NO_BASELINE_PROMOTION']}
    from .alignment_history import _exclusive_json
    _exclusive_json(dest/'summary.json',value); return {'path':str(dest/'summary.json'),'completed':len(results),'cancelled':cancel.is_set()}
