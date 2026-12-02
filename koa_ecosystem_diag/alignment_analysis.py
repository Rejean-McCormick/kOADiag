"""A2/A3 local candidate analysis. No network, owner execution or qualification.

Declared package requirements and exact Daat/IK pins are directed dependencies.
Historical boundary records are flows: never silently reverse them into dependencies.
"""
from __future__ import annotations
import hashlib
import json
import re
from collections import defaultdict, deque
from pathlib import Path, PurePosixPath
from .version_inventory import REGISTRY, _registry, _read, _safe, _source, _check, _git
from . import boundary_registry
from .alignment_discovery import REQ_FILE, cfg, requirements, extra_manifest_rows

RULE = 'koa.alignment.local-candidate/2'
PRIORITY = {'UNKNOWN':0, 'REVALIDATE':1, 'BLOCKED':2, 'MISALIGNED':3}
TOOL = Path(__file__).resolve().parents[1]


def bytes_for(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf-8')


def digest(value):
    return hashlib.sha256(bytes_for(value)).hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stable_id(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=True, separators=(',', ':')).encode()).hexdigest()[:32]


def _name(name, kind):
    return re.sub(r'[-_.]+', '-', name).lower() if kind == 'python' else name


def _ecosystem(kind):
    return 'python' if kind in ('pep621','poetry','setup-cfg') else kind


def constraint_result(dialect, constraint, version):
    """Only supported dialects/expressions; never guess from lexical comparison."""
    if not constraint or not version:
        return 'UNKNOWN'
    if dialect == 'EXACT':
        return 'SATISFIED' if constraint == version else 'VIOLATED'
    if dialect == 'PEP440':
        try:
            from packaging.specifiers import SpecifierSet
            from packaging.version import Version
            return 'SATISFIED' if SpecifierSet(constraint).contains(Version(version)) else 'VIOLATED'
        except (ImportError, ValueError):
            return 'UNKNOWN'
    if dialect == 'SEMVER':
        # Exact npm versions only. Ranges, tags, workspaces, aliases are UNKNOWN.
        atom = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?'
        def valid(s):
            if not re.fullmatch(atom,s): return False
            core=s.split('+')[0]; pre=core.partition('-')[2]
            return all(not (x.isdigit() and len(x)>1 and x[0]=='0') for x in pre.split('.'))
        if valid(constraint) and valid(version):
            return 'SATISFIED' if constraint.split('+')[0] == version.split('+')[0] else 'VIOLATED'
    return 'UNKNOWN'


def manifest_requirements(raw, kind):
    """(name, dialect, constraint, declaration, optional/contextual)."""
    text=raw.decode('utf-8-sig')
    if kind=='npm':
        obj=json.loads(text)
        for section in ('dependencies','peerDependencies','optionalDependencies'):
            deps=obj.get(section,{})
            if not isinstance(deps,dict): continue
            for name, value in deps.items():
                if isinstance(value,str):
                    yield name,'SEMVER',value if re.fullmatch(r'[0-9A-Za-z.*~^<>=|+ -]{1,160}',value) else None,section,section!='dependencies' or name in obj.get('optionalDependencies',{})
    elif kind in ('pep621','poetry','cargo'):
        import tomllib
        obj=tomllib.loads(text)
        if kind=='pep621':
            from packaging.requirements import Requirement
            p=obj.get('project',{})
            groups=[('dependencies',p.get('dependencies',[]),False)]
            groups += [('optional:'+k,v,True) for k,v in p.get('optional-dependencies',{}).items()]
            for group,values,optional in groups:
                for value in values:
                    try: req=Requirement(value)
                    except (ValueError, TypeError): continue
                    yield req.name,'OPAQUE' if req.url else 'PEP440',None if req.url else str(req.specifier) or None,group,optional or bool(req.marker or req.extras)
        elif kind=='poetry':
            for name,value in obj.get('tool',{}).get('poetry',{}).get('dependencies',{}).items():
                if name.lower()=='python': continue
                # Poetry syntax is not PEP440 by default.
                yield name,'OPAQUE',None,'poetry',isinstance(value,dict)
        else:
            for section in ('dependencies','build-dependencies','dev-dependencies'):
                for name,value in obj.get(section,{}).items():
                    dep=value.get('package',name) if isinstance(value,dict) else name
                    yield dep,'OPAQUE',None,section,section!='dependencies' or isinstance(value,dict)


def load_reference(folder):
    """Explicit old observation, NOT a trusted/qualified baseline."""
    from .alignment_cli import validate
    root=Path(folder).expanduser().resolve(strict=True)
    sums=json.loads(_read(root,root/'SHA256SUMS.json',2_000_000))
    result=[]
    for name in ('inventory.json','observation-details.json','alignment-details.json'):
        if name not in sums and name=='alignment-details.json':
            result.append(None); continue
        raw=_read(root,root/name,40_000_000)
        if sha(raw)!=sums.get(name): raise ValueError('REFERENCE_DIGEST_MISMATCH')
        result.append(json.loads(raw))
    validate(result[0]); rid=result[0]['run_id']
    if any(x is not None and x.get('run_id')!=rid for x in result): raise ValueError('REFERENCE_RUN_MISMATCH')
    if result[2] is not None and result[2].get('format')!='koa.alignment.analysis-details.v1': raise ValueError('REFERENCE_FORMAT')
    return tuple(result)


def changes(current, old):
    """Observed differences only; dirty without fingerprint is uncertain."""
    prev={r['id']:r for r in old[0]['components']} if old else {}
    changed=defaultdict(set); notes=defaultdict(set)
    seen=set()
    for row in current['components']:
        cid=row['id']; repo=row['repo_id']; seen.add(cid)
        local=row['positions']['local'] or {}
        if row['dirty']=='DIRTY': notes[repo].add('DIRTY_TREE_UNPINNED')
        if not old: continue
        if cid not in prev:
            changed[repo].add('COMPONENT_NEW'); continue
        other=prev[cid]['positions']['local'] or {}
        for key, code in [('version','VERSION_CHANGED'),('revision','REVISION_CHANGED')]:
            if local.get(key) and other.get(key) and local[key]!=other[key]: changed[repo].add(code)
            elif local.get(key)!=other.get(key): notes[repo].add('OBSERVATION_CHANGED_OR_MISSING')
        a=(local.get('source') or {}).get('sha256'); b=(other.get('source') or {}).get('sha256')
        if a and b and a!=b: changed[repo].add('MANIFEST_DIGEST_CHANGED')
        if row['coverage']!=prev[cid]['coverage']: notes[repo].add('COVERAGE_CHANGED')
    for cid,row in prev.items():
        if cid not in seen: notes[row['repo_id']].add('COMPONENT_NOT_OBSERVED_NOW')
    return changed,notes


def propagation(edges, seeds, repo_of):
    """Conservative reverse graph, only directed declarations, no flow reversal."""
    reverse=defaultdict(list)
    for e in edges:
        if e['review'] in ('REJECTED','DEFERRED'): continue
        if e['required'] is False: continue
        reverse[repo_of[e['provider']]].append((repo_of[e['consumer']],e['edge_id']))
    paths=defaultdict(dict)
    for seed in sorted(seeds):
        q=deque([(seed,[])]); seen={seed}
        while q:
            node,path=q.popleft()
            for target,eid in sorted(reverse[node]):
                if target in seen: continue
                seen.add(target); nextpath=path+[eid]; paths[target][seed]=nextpath; q.append((target,nextpath))
    return dict(paths)


def ordered_actions(actions, edges, repo_of):
    """SCC of action owners (mutual reachability), DAG between SCCs."""
    owners={a['owner'] for a in actions}; graph={o:set() for o in owners}
    byid={e['edge_id']:e for e in edges}
    for a in actions:
        for eid in a['edge_ids']:
            e=byid[eid]; provider=repo_of[e['provider']]
            if provider in owners and provider!=a['owner']: graph[a['owner']].add(provider)
    def reachable(start):
        seen={start}; q=[start]
        while q:
            for node in graph[q.pop()]-seen: seen.add(node); q.append(node)
        return seen
    reach={o:reachable(o) for o in owners}; groups=[]; remaining=set(owners)
    while remaining:
        o=min(remaining); group={p for p in reach[o] if o in reach[p]}; groups.append(group); remaining-=group
    groupof={o:i for i,g in enumerate(groups) for o in g}
    for a in actions:
        a['depends_on']=sorted(b['id'] for b in actions if b['owner'] in graph[a['owner']] and groupof[b['owner']]!=groupof[a['owner']])
    todo={a['id']:a for a in actions}; ordered=[]; done=set()
    while todo:
        ready=sorted(k for k,a in todo.items() if set(a['depends_on'])<=done)
        if not ready: raise ValueError('ACTION_CYCLE')
        for k in ready: ordered.append(todo.pop(k)); done.add(k)
    return ordered,[sorted(g) for g in groups if len(g)>1]


def analyse(root, inventory, details, *, registry=None, reference=None, stop=None, progress=None, verify_progress=None, tool=None):
    root=Path(root).resolve(strict=True); tool=Path(tool or TOOL).resolve()
    folder=Path(registry).absolute() if registry else root/REGISTRY
    entries,sources=_registry(root,folder)
    if [(s['locator'],s['sha256']) for s in sources]!=[(s['locator'],s['sha256']) for s in inventory['sources']]: raise ValueError('REGISTRY_CHANGED')
    paths={rid:root/rel for rid,_,rel in entries}
    repos={r['repo_id']:r for r in details['repositories']}
    components={c['id']:c for c in inventory['components']}; repo_of={k:v['repo_id'] for k,v in components.items()}
    if set(paths)!=set(repos): raise ValueError('INVENTORY_SCOPE_MISMATCH')
    edges=[]; observations={}; gaps=[]; flows=[]; observed_files={}; unstable=set()
    def read(rid,relative):
        p=PurePosixPath(relative)
        if p.is_absolute() or '..' in p.parts or '\\' in relative or ':' in relative: raise ValueError('UNSAFE_RELATIVE_PATH')
        file=paths[rid]/relative; raw=_read(root,file,2_000_000); observed_files[(rid,relative)]=sha(raw); return raw
    def gap(code, repo=None, detail=None): gaps.append({'code':code,'repo_id':repo,'detail':detail})
    def add(consumer,provider,capability,source,*,dialect='OPAQUE',constraint=None,contract=None,contract_version=None,expected=None,info=None):
        eid=stable_id(consumer,provider,capability,source['locator'])
        if eid in observations:
            observations[eid]['ambiguous_declaration']=True
            gap('DUPLICATE_REQUIREMENT',repo_of[consumer],eid)
            return
        e={'edge_id':eid,'boundary_key':None,'consumer':consumer,'provider':provider,'capability':capability,'contract_id':contract,'contract_version':contract_version,'expected_digest':expected,'dialect':dialect,'constraint':constraint,'review':'UNREVIEWED','required':None,'source':source}
        edges.append(e); observations[eid]=info or {}
        observations[eid]['rule_sha256']=digest({**e,'source':{k:v for k,v in source.items() if k!='observed_at'}})
    lookup=defaultdict(set)
    for rid,record in repos.items():
        for p in record['packages']:
            if p['package']:
                kind=_ecosystem(p['kind']); lookup[(kind,_name(p['package'],kind))].add(rid+'::'+p['key'])
    for i,(rid,record) in enumerate(repos.items()):
        _check(stop)
        if progress: progress(i,len(repos),rid)
        for p in record['packages']:
            _check(stop)
            if p['kind'] not in ('npm','pep621','poetry','cargo'): continue
            relative=p['key'].rsplit('#',1)[0]
            try:
                raw=read(rid,relative)
                if sha(raw)!=p['source']['sha256']:
                    unstable.add(rid); raise ValueError('MANIFEST_CHANGED')
                explicit=list(extra_manifest_rows(raw,p['kind']))
                for name,section,target,optional in explicit:
                    matches=[r for r in repos if r.casefold()==target]
                    if len(matches)==1 and matches[0]!=rid:
                        add(rid+'::'+p['key'],matches[0],f'git-declaration:{name}:{section}',p['source'],info={'kind':'DECLARATION','constraint_result':'UNKNOWN','contextual':optional})
                for name,dialect,constraint,section,optional in manifest_requirements(raw,p['kind']):
                    if any(n==name and sec==section for n,sec,_,_ in explicit): continue
                    if dialect=='OPAQUE' and constraint is None and p['kind']=='pep621': continue
                    kind=_ecosystem(p['kind']); candidates=sorted(lookup[(kind,_name(name,kind))])
                    if not candidates: continue # external or undiscovered; never assert non-dependency
                    if len(candidates)!=1:
                        gap('AMBIGUOUS_PACKAGE',rid,name); continue
                    provider=candidates[0]; consumer=rid+'::'+p['key']
                    if repo_of[provider]==rid: continue
                    local=components[provider]['positions']['local'] or {}
                    verdict=constraint_result(dialect,constraint,local.get('version')) if not optional else 'UNKNOWN'
                    add(consumer,provider,f'package:{name}:{section}',p['source'],dialect=dialect,constraint=constraint,info={'kind':'PACKAGE','constraint_result':verdict,'contextual':optional,'provider_version':local.get('version')})
            except (OSError,ValueError,TypeError,AttributeError,ImportError): gap('MANIFEST_REQUIREMENTS_UNAVAILABLE',rid,relative)
    # Root requirements files and observed setup.cfg install_requires. No includes.
    from itertools import islice
    for rid,record in repos.items():
        _check(stop)
        if record['coverage']=='MISSING': continue
        sources_to_scan=[]
        try:
            root_dir=_safe(root,paths[rid]); entries=list(islice(root_dir.iterdir(),4001))
            if len(entries)>4000: gap('REQUIREMENTS_DIRECTORY_LIMIT',rid)
            else:
                for f in sorted(entries,key=lambda p:p.name):
                    if REQ_FILE.fullmatch(f.name): sources_to_scan.append((f.name,None,f.name.casefold()!='requirements.txt'))
        except (OSError,ValueError): gap('REQUIREMENTS_DIRECTORY_UNAVAILABLE',rid)
        for p in record['packages']:
            if p['kind']=='setup-cfg': sources_to_scan.append((p['key'].rsplit('#',1)[0],p,False))
        if len(sources_to_scan)>100:
            gap('REQUIREMENTS_FILE_LIMIT',rid); continue
        for relative,p,contextual in sources_to_scan:
            _check(stop)
            try:
                raw=read(rid,relative)
                if p and sha(raw)!=p['source']['sha256']:
                    unstable.add(rid); raise ValueError('MANIFEST_CHANGED')
                text=cfg(raw).get('options','install_requires',fallback='') if p else raw.decode('utf-8-sig')
                reqs,skipped=requirements(text,contextual)
                if skipped: gap('UNSUPPORTED_REQUIREMENT_LINES',rid,relative)
                consumer=rid+'::'+p['key'] if p else rid
                source=_source('OWNER_MANIFEST',rid+':'+relative,raw)
                for name,dialect,constraint,optional,target in reqs:
                    _check(stop)
                    candidates=([r for r in repos if r.casefold()==target] if target else sorted(lookup[('python',_name(name,'python'))]))
                    if len(candidates)>1: gap('AMBIGUOUS_PACKAGE',rid,name); continue
                    if not candidates or repo_of[candidates[0]]==rid: continue
                    provider=candidates[0]; local=components[provider]['positions']['local'] or {}
                    verdict=constraint_result(dialect,constraint,local.get('version')) if not optional and not target else 'UNKNOWN'
                    add(consumer,provider,'requirement:'+ (name or provider),source,dialect=dialect,constraint=constraint,info={'kind':'DECLARATION' if target else 'PACKAGE','constraint_result':verdict,'contextual':optional,'provider_version':local.get('version')})
            except (OSError,ValueError,TypeError,AttributeError): gap('REQUIREMENTS_UNAVAILABLE',rid,relative)
    # Actual Daat owner inventory (two copies) and IK contract layout from the snapshots.
    short=defaultdict(list)
    for rid in repos: short[rid.split('/')[-1].casefold()].append(rid)
    daat=short['daat']; ik=short['interaction-kernel']
    if len(daat)==len(ik)==1:
        c,p=daat[0],ik[0]
        for base in ('contracts/owners/ik','src/daat/resources/contracts/owners/ik'):
            _check(stop)
            loc=base+'/SHA256SUMS.json'
            try:
                raw=read(c,loc); obj=json.loads(raw); files=obj['files']
                if obj['algorithm']!='sha256' or not isinstance(files,dict) or len(files)>300: raise ValueError('PIN_FORMAT')
                for rel,expected in sorted(files.items()):
                    _check(stop)
                    if not isinstance(expected,str) or not re.fullmatch('[0-9a-f]{64}',expected): gap('PIN_INVALID',c,rel); continue
                    if rel=='kristal.lock.json': upstream='adapters/daat/kristal.lock.json'
                    elif rel in ('artifact-ref.schema.json','envelope.schema.json','export-manifest.schema.json','receipt.schema.json'): upstream='contracts/schemas/'+rel
                    elif re.fullmatch(r'profiles/kristal/[A-Za-z0-9_.-]+/[0-9A-Za-z.-]+/(?:profile|payload.schema)\.json',rel): upstream='contracts/'+rel
                    else: gap('PIN_MAPPING_UNKNOWN',c,rel); continue
                    def hash_or_none(r,f):
                        try: return sha(read(r,f))
                        except (OSError,ValueError): return None
                    copy=hash_or_none(c,base+'/'+rel); owner=hash_or_none(p,upstream)
                    contract_id=rel; contract_version=None
                    if rel.startswith('profiles/kristal/'):
                        contract_id,contract_version=rel.split('/')[2:4]
                    add(c,p,'ik-pin:'+base+'/'+rel,_source('OWNER_MANIFEST',c+':'+loc,raw),expected=expected,contract=contract_id,contract_version=contract_version,info={'kind':'PIN','consumer_path':base+'/'+rel,'provider_path':upstream,'consumer_sha256':copy,'provider_sha256':owner,'pin_result':'COPY_DIFFERS' if copy and copy!=expected else 'MISSING' if not copy or not owner else 'OWNER_DIFFERS' if owner!=expected else 'MATCH'})
            except (OSError,ValueError,TypeError,KeyError): gap('IK_PIN_INVENTORY_UNAVAILABLE',c,loc)
    # Historical flow records are displayed independently, retaining original identity.
    def resolve(name):
        if name in repos: return name
        candidates=short[str(name).casefold()]; return candidates[0] if len(candidates)==1 else None
    try:
        bp=tool/boundary_registry.FILENAME
        raw=_read(tool,bp,6_000_000); data=boundary_registry.read(tool)
        if sha(_read(tool,bp,6_000_000))!=sha(raw): raise ValueError('BOUNDARY_REGISTRY_CHANGED')
        for row in data['relations']:
            src,dst=resolve(row['source_repo']),resolve(row['target_repo'])
            flows.append({'boundary_key':row['boundary_key'],'source':src,'target':dst,'source_label':row['source_repo'],'target_label':row['target_repo'],'contract':row['contract'],'review':row['review_status'],'required':row['required'],'source_sha256':sha(raw)})
            if not src or not dst: gap('BOUNDARY_IDENTITY_UNRESOLVED',None,row['boundary_key'])
    except (OSError,ValueError,KeyError,TypeError): gap('BOUNDARY_REGISTRY_UNAVAILABLE')
    # Optional explicit local decisions scoped to exact observed requirement.
    approvals={}; review_source=None
    try:
        rp=tool/'koa-alignment-reviews.local.json'
        if rp.exists():
            raw=_read(tool,rp,2_000_000); review=json.loads(raw)
            if review.get('format')!='koa.alignment.local-reviews.v1' or not isinstance(review.get('reviews'),list): raise ValueError('REVIEW_FORMAT')
            for r in review['reviews']:
                if set(r)!= {'edge_id','rule_sha256','required','review'} or type(r['required']) is not bool or r['review']!='APPROVED' or r['edge_id'] in approvals: raise ValueError('REVIEW_ENTRY')
                approvals[r['edge_id']]=r
            if sha(_read(tool,rp,2_000_000))!=sha(raw): raise ValueError('REVIEW_CHANGED')
            review_source=_source('CONFIGURATION',rp.name,raw)
    except (OSError,ValueError,TypeError,AttributeError): approvals={}; gap('LOCAL_REVIEW_INVALID')
    for e in edges:
        a=approvals.get(e['edge_id']); info=observations[e['edge_id']]
        if a and a['rule_sha256']==info['rule_sha256'] and not info.get('ambiguous_declaration'):
            e['review']='APPROVED'; e['required']=a['required']
        elif a: gap('LOCAL_REVIEW_STALE',repo_of[e['consumer']],e['edge_id'])
    # Recheck inputs and Git revisions after dependency collection. Unknown identity
    # never produces a red/green verdict. Dirty trees remain unqualified.
    for (rid,rel),expected in list(observed_files.items()):
        _check(stop)
        try:
            if sha(_read(root,paths[rid]/rel,2_000_000))!=expected: unstable.add(rid)
        except (OSError,ValueError): unstable.add(rid)
    endpoints={repo_of[e[k]] for e in edges for k in ('consumer','provider')}
    for index,rid in enumerate(sorted(endpoints)):
        _check(stop)
        if verify_progress: verify_progress(index,len(endpoints),rid)
        try:
            git,warnings=_git(root,_safe(root,paths[rid]),stop)
            prior=repos[rid]['git']
            if any(git.get(k)!=prior.get(k) for k in ('revision','dirty','tracking_revision','branch')) or 'HEAD_CHANGED' in warnings or (git.get('_origin_id') or '').casefold()!=rid.casefold(): unstable.add(rid)
        except (OSError,ValueError): unstable.add(rid)
    if verify_progress: verify_progress(len(endpoints),len(endpoints),None)
    for rid in sorted(unstable): gap('INPUT_CHANGED_OR_IDENTITY_UNVERIFIED',rid)
    for s in sources:
        if sha(_read(root,root/s['locator']))!=s['sha256']: raise ValueError('REGISTRY_CHANGED')
    changed,notes=changes(inventory,reference)
    previous=reference[2].get('observations',{}) if reference and reference[2] else {}
    for e in edges:
        info=observations[e['edge_id']]; old=previous.get(e['edge_id'],{})
        for key,who in [('provider_sha256','provider'),('consumer_sha256','consumer')]:
            if old.get(key) and info.get(key) and old[key]!=info[key]: changed[repo_of[e[who]]].add('CONTRACT_DIGEST_CHANGED')
    previous_edges=reference[2].get('edge_index',{}) if reference and reference[2] else {}
    retired=[]
    for eid,old in previous_edges.items():
        if eid not in observations and isinstance(old,dict):
            c=old.get('consumer_repo'); p=old.get('provider_repo')
            if c in repos and p in repos:
                retired.append({'edge_id':eid,'consumer_repo':c,'provider_repo':p,'reason':'DEPENDENCY_NOT_OBSERVED_NOW'})
                notes[c].add('DEPENDENCY_NOT_OBSERVED_NOW')
    seeds=set(changed)|{r for r,v in notes.items() if 'DIRTY_TREE_UNPINNED' in v}
    impact=propagation([e for e in edges if not observations[e['edge_id']].get('contextual') and not observations[e['edge_id']].get('ambiguous_declaration')],seeds,repo_of)
    results=[]; actions=[]; candidate_review=defaultdict(list); statuses={r:'UNKNOWN' for r in repos}
    def promote(r,status):
        if PRIORITY.get(status,0)>PRIORITY[statuses[r]]: statuses[r]=status
    for e in sorted(edges,key=lambda e:e['edge_id']):
        _check(stop); eid=e['edge_id']; info=observations[eid]; c,p=repo_of[e['consumer']],repo_of[e['provider']]
        approved=e['review']=='APPROVED' and e['required'] is True; reasons=[]; status='UNKNOWN'; action='REVIEW'
        if approved and repos[p]['coverage']=='MISSING': status='BLOCKED'; reasons.append('REQUIRED_PROVIDER_MISSING'); action='RESOLVE_BLOCKER'
        elif c in unstable or p in unstable or any(repos[r]['git']['identity']!='MATCH' or not repos[r]['git']['revision'] for r in (c,p)):
            reasons.append('IDENTITY_OR_INPUT_UNVERIFIED')
        elif info['kind']=='PIN':
            result=info['pin_result']; reasons.append('PIN_'+result)
            if result=='COPY_DIFFERS' and approved: status='MISALIGNED'; action='ADAPT'
            elif result in ('COPY_DIFFERS','OWNER_DIFFERS'): status='REVALIDATE'; action='REVIEW'
            elif result=='MATCH':
                reasons.append('NO_CURRENT_RUNTIME_PROOF')
                if approved: status='REVALIDATE'; action='REVALIDATE'
        else:
            result=info['constraint_result']; reasons.append('CONSTRAINT_'+result)
            if approved and result=='VIOLATED': status='MISALIGNED'; action='ADAPT'
            elif approved and result=='SATISFIED': status='REVALIDATE'; action='REVALIDATE'; reasons.append('NO_CURRENT_RUNTIME_PROOF')
        if not approved and (info.get('constraint_result')=='VIOLATED' or info.get('pin_result') in ('COPY_DIFFERS','OWNER_DIFFERS')):
            candidate_review[c].append(eid)
            reasons.append('CANDIDATE_DISCREPANCY_REQUIRES_REVIEW')
        affected=p in seeds or p in impact or c in seeds
        if affected and e['required'] is not False:
            reasons.append('POTENTIAL_CHANGE_IMPACT')
            if status=='UNKNOWN' and approved and c not in unstable and p not in unstable and all(repos[r]['git']['identity']=='MATCH' and repos[r]['git']['revision'] for r in (c,p)) and not info.get('contextual'): status='REVALIDATE'; action='REVALIDATE'
        if not approved: reasons.append('REQUIREMENT_NOT_APPROVED_FOR_LOCAL_ALIGNMENT')
        results.append({'edge_id':eid,'status':status,'reasons':reasons,'evidence':[]}); promote(c,status)
        actions.append({'id':stable_id('action',eid),'kind':action,'owner':c,'edge_ids':[eid],'depends_on':[],'reasons':reasons,'test_ids':[],'acceptance':'OWNER_REVIEW_OR_EXACT_NATIVE_PROOF_REQUIRED'})
    for f in flows:
        c,p=f['source'],f['target']; f['status']='UNKNOWN'; f['reason']='FLOW_NOT_DEPENDENCY'
        if f['review'] in ('REJECTED','DEFERRED'): f['reason']='INACTIVE_REVIEW'; continue
        if c and p and (c in seeds or p in seeds or c in impact or p in impact): f['reason']='FLOW_REVIEW_POTENTIALLY_AFFECTED'
        if f['review']=='APPROVED' and f['required'] is True and c and p:
            if any(repos[r]['coverage']=='MISSING' for r in (c,p)):
                f['status']='BLOCKED'; f['reason']='REQUIRED_FLOW_ENDPOINT_MISSING'
            elif c in seeds or p in seeds or c in impact or p in impact:
                f['status']='REVALIDATE'; f['reason']='REVIEWED_FLOW_POTENTIALLY_AFFECTED'
            for r in (c,p): promote(r,f['status'])
    actions,cycles=ordered_actions(actions,edges,repo_of)
    deps={'format':'koa.alignment.dependencies.v1','run_id':inventory['run_id'],'edges':sorted(edges,key=lambda e:e['edge_id'])}
    report={'format':'koa.alignment.report.v1','run_id':inventory['run_id'],'mode':'OBSERVATION','inventory_sha256':digest(inventory),'dependencies_sha256':digest(deps),'rule_revision':RULE,'coverage':'PARTIAL','results':results,'actions':actions}
    extra={'format':'koa.alignment.analysis-details.v1','run_id':inventory['run_id'],'reference_run_id':reference[0]['run_id'] if reference else None,'changes':{r:sorted(v) for r,v in changed.items()},'uncertainties':{r:sorted(v) for r,v in notes.items()},'potential_impacts':impact,'repository_status':statuses,'candidate_discrepancies':dict(candidate_review),'observations':observations,'historical_flows':flows,'gaps':gaps,'coordination_cycles':cycles,'edge_index':{e['edge_id']:{'consumer_repo':repo_of[e['consumer']],'provider_repo':repo_of[e['provider']]} for e in edges},'retired_dependencies':retired,'review_source':review_source,'qualification':'NOT_EVALUATED'}
    _check(stop)
    if progress: progress(len(repos),len(repos),None)
    return deps,report,extra
