"""Private, local observation archive and pure comparisons. No owner execution."""
from __future__ import annotations
import csv
import hashlib
import json
import os
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from .alignment_analysis import changes, propagation, constraint_result, sha, digest
from .version_inventory import _read, _safe

RUN = re.compile(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}')
FILES = ('inventory.json', 'observation-details.json', 'dependencies.json', 'report.json', 'alignment-details.json')


def history_directory(root):
    # No repo writes: scope the archive by normalized absolute root, not by a fixed count.
    key = hashlib.sha256(os.path.normcase(str(Path(root).expanduser().resolve())).encode('utf-8')).hexdigest()[:24]
    base = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share')
    return base/'kOADiag'/'alignment'/key


def load_run(folder):
    from .alignment_cli import validate, validate_analysis
    path = Path(folder).expanduser().absolute()
    if path.is_symlink() or getattr(path.lstat(),'st_file_attributes',0)&0x400: raise ValueError('HISTORY_LINK_REFUSED')
    path = path.resolve(strict=True)
    sums = json.loads(_read(path, path/'SHA256SUMS.json', 2_000_000))
    if not isinstance(sums, dict) or set(sums) not in (set(FILES[:2]), set(FILES)):
        raise ValueError('HISTORY_FILE_SET')
    objects = []
    for name in FILES:
        if name not in sums: break
        raw = _read(path, path/name, 40_000_000)
        if sha(raw) != sums[name]: raise ValueError('HISTORY_DIGEST_MISMATCH')
        objects.append(json.loads(raw))
    inv, details = objects[:2]; validate(inv)
    if inv['mode'] != 'OBSERVATION' or not RUN.fullmatch(inv['run_id']) or path.name != inv['run_id']:
        raise ValueError('HISTORY_NOT_OBSERVATION')
    if details['run_id'] != inv['run_id'] or details['format'] != 'koa.alignment.observation-details.v1' or details['qualification'] != 'NOT_EVALUATED':
        raise ValueError('HISTORY_DETAILS_INVALID')
    ids = {x['repo_id'] for x in inv['components'] if x['component_kind']=='repository'}
    if len(details['repositories']) != len(ids) or {x['repo_id'] for x in details['repositories']} != ids or details['registry_count'] != len(ids):
        raise ValueError('HISTORY_SCOPE_INVALID')
    analysis = tuple(objects[2:]) if len(objects)==5 else None
    if analysis:
        validate_analysis(inv,*analysis)
        if analysis[1]['mode']!='OBSERVATION' or analysis[2]['qualification']!='NOT_EVALUATED':
            raise ValueError('HISTORY_NOT_OBSERVATION')
    return (inv,details),analysis


def archive(base, result, analysis):
    from .alignment_cli import save
    if result[0]['mode']!='OBSERVATION' or analysis is None or analysis[1]['mode']!='OBSERVATION':
        raise ValueError('ARCHIVE_OBSERVATION_ONLY')
    base=Path(base); base.mkdir(parents=True,exist_ok=True)
    return save(*result,base,analysis=analysis)


def list_runs(base):
    """List directory names only; verify complete content when opened."""
    base=Path(base)
    if not base.exists(): return []
    return sorted((p for p in base.iterdir() if RUN.fullmatch(p.name) and p.is_dir() and not p.is_symlink()),key=lambda p:(p.stat().st_mtime_ns,p.name),reverse=True)


def latest_reference(base):
    # Fail explicitly if newest archive is damaged; never silently substitute an older one.
    paths=list_runs(base)
    if not paths: return None
    result,analysis=load_run(paths[0]); return (*result,analysis[2] if analysis else None)


def eligible(analysis):
    if analysis is None: return []
    deps,_,extra=analysis
    return [e for e in deps['edges'] if not extra['observations'][e['edge_id']].get('contextual') and not extra['observations'][e['edge_id']].get('ambiguous_declaration') and e['review'] not in ('REJECTED','DEFERRED') and e['required'] is not False]


def compare(before, after):
    """Comparison of two immutable observations, not a new runtime verdict."""
    (old,od),oa=before; (new,nd),na=after
    changed,notes=changes(new,(old,od,oa[2] if oa else None))
    old_obs=oa[2]['observations'] if oa else {}; new_obs=na[2]['observations'] if na else {}
    if na:
        for eid,obs in new_obs.items():
            prior=old_obs.get(eid,{})
            edge=na[2]['edge_index'][eid]
            for field,side in [('provider_sha256','provider_repo'),('consumer_sha256','consumer_repo')]:
                if prior.get(field) and obs.get(field) and prior[field]!=obs[field]: changed[edge[side]].add('CONTRACT_DIGEST_CHANGED')
    repo_of={c['id']:c['repo_id'] for c in new['components']}
    seeds=set(changed)|{r for r,v in notes.items() if 'DIRTY_TREE_UNPINNED' in v}
    return {'format':'koa.alignment.historical-comparison.v1','before':old['run_id'],'after':new['run_id'],'coverage':'PARTIAL','qualification':'NOT_EVALUATED','changes':{r:sorted(v) for r,v in sorted(changed.items())},'uncertainties':{r:sorted(v) for r,v in sorted(notes.items())},'added_dependencies':sorted(set(new_obs)-set(old_obs)) if oa and na else None,'removed_dependencies':sorted(set(old_obs)-set(new_obs)) if oa and na else None,'potential_impacts':propagation(eligible(na),seeds,repo_of)}


def simulate(result, analysis, component, version=None):
    """Hypothetical change; exact package constraints only, no inferred owner evidence."""
    inv,_=result
    if analysis is None: raise ValueError('ANALYSIS_REQUIRED')
    rows={c['id']:c for c in inv['components']}
    if component not in rows: raise ValueError('UNKNOWN_COMPONENT')
    if version is not None:
        version=version.strip()
        if not version or len(version)>128 or any(ord(c)<32 for c in version): raise ValueError('INVALID_TARGET_VERSION')
    repo_of={k:v['repo_id'] for k,v in rows.items()}; rid=repo_of[component]
    edges=eligible(analysis); extra=analysis[2]
    direct=[]
    for e in edges:
        if repo_of[e['provider']]!=rid: continue
        info=extra['observations'][e['edge_id']]
        verdict='UNKNOWN'
        if e['provider']==component and version and info['kind']=='PACKAGE':
            verdict=constraint_result(e['dialect'],e['constraint'],version)
        direct.append({'edge_id':e['edge_id'],'consumer':e['consumer'],'provider':e['provider'],'capability':e['capability'],'hypothetical_constraint':verdict,'action':'REVIEW' if verdict!='SATISFIED' else 'REVALIDATE'})
    return {'format':'koa.alignment.simulation.v1','mode':'SIMULATION','source_run_id':inv['run_id'],'source_inventory_sha256':digest(inv),'source_dependencies_sha256':digest(analysis[0]),'component':component,'target_version':version,'coverage':'PARTIAL','qualification':'NOT_EVALUATED','direct':direct,'potential_impacts':propagation(edges,{rid},repo_of),'limits':['NO_RUNTIME_PROOF','REPOSITORY_LEVEL_TRANSITIVE_APPROXIMATION','UNKNOWN_CONTRACT_CHANGES','NO_SOURCE_MUTATION']}


def matrix_data(result,analysis):
    ids=sorted(c['repo_id'] for c in result[0]['components'] if c['component_kind']=='repository')
    cells=defaultdict(list)
    if analysis:
        deps,report,extra=analysis; statuses={r['edge_id']:r for r in report['results']}
        repo_of={c['id']:c['repo_id'] for c in result[0]['components']}
        for e in deps['edges']:
            eid=e['edge_id']; cells[(repo_of[e['consumer']],repo_of[e['provider']])].append({'edge':e,'result':statuses[eid],'observation':extra['observations'][eid]})
    return ids,dict(cells)


def _exclusive_json(path,data):
    with path.open('x',encoding='utf-8') as f:
        try: json.dump(data,f,ensure_ascii=False,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        except BaseException:
            f.close(); path.unlink(missing_ok=True); raise
    return path


def create_baseline(base,run,label):
    base=Path(base).resolve(); run=Path(run).absolute()
    if run.parent.resolve()!=base: raise ValueError('BASELINE_REQUIRES_LOCAL_ARCHIVE')
    result,analysis=load_run(run)
    if analysis is None: raise ValueError('ANALYSIS_REQUIRED')
    label=label.strip()
    if not label or len(label)>160 or any(ord(c)<32 for c in label): raise ValueError('INVALID_BASELINE_LABEL')
    inv=result[0]; folder=_safe(base,base/'baselines'); folder.mkdir(parents=True,exist_ok=True)
    bid=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:12]
    data={'format':'koa.alignment.baseline-candidate.v1','baseline_id':bid,'label':label,'created_at':datetime.now(timezone.utc).isoformat(),'run_id':inv['run_id'],'inventory_sha256':digest(inv),'dependencies_sha256':digest(analysis[0]),'report_sha256':digest(analysis[1]),'state':'CANDIDATE','qualification':'NOT_EVALUATED','reason':'OWNER_PROOFS_AND_EXPLICIT_REVIEW_REQUIRED'}
    return _exclusive_json(folder/(bid+'.json'),data)


def load_baseline(base,path):
    base=Path(base).resolve(); path=Path(path).absolute()
    if path.parent!=base/'baselines' or not RUN.fullmatch(path.stem): raise ValueError('INVALID_BASELINE_PATH')
    data=json.loads(_read(base,path,100_000))
    if data.get('format')!='koa.alignment.baseline-candidate.v1' or data.get('state')!='CANDIDATE' or data.get('qualification')!='NOT_EVALUATED' or data.get('baseline_id')!=path.stem or not RUN.fullmatch(data.get('run_id','')):
        raise ValueError('BASELINE_FORMAT')
    result,analysis=load_run(_safe(base,base/data['run_id']))
    if not analysis or any(data.get(k)!=digest(obj) for k,obj in [('inventory_sha256',result[0]),('dependencies_sha256',analysis[0]),('report_sha256',analysis[1])]):
        raise ValueError('BASELINE_DIGEST_MISMATCH')
    return data


def csv_export(path,result,analysis):
    def cell(v):
        text=str(v if v is not None else '')
        return "'"+text if text.lstrip().startswith(('=','+','-','@')) or text.startswith(('\t','\r','\n')) else text
    extra=analysis[2] if analysis else {}; path=Path(path)
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        try:
            w=csv.writer(f,delimiter=';'); w.writerow(['run_id','repo_id','component_id','scope','local_version','revision','dirty','coverage','compatibility','changed','potential_impact'])
            for c in result[0]['components']:
                rid=c['repo_id']; local=c['positions']['local'] or {}
                w.writerow([cell(x) for x in (result[0]['run_id'],rid,c['id'],c['scope'],local.get('version'),local.get('revision'),c['dirty'],c['coverage'],extra.get('repository_status',{}).get(rid,'UNKNOWN'),rid in extra.get('changes',{}),rid in extra.get('potential_impacts',{}))])
        except BaseException:
            f.close(); path.unlink(missing_ok=True); raise
    return path
