"""A18 explicit, point-in-time readiness gate. No independent E2E witness yet.
No dependency or flow becomes qualified on owner declarations alone.
"""
from datetime import datetime, timezone
from pathlib import Path
from . import contract_catalog as c, contract_discovery as d, owner_evidence as e
from .alignment_analysis import analyse, digest, propagation
from .alignment_qualification import _checked, private_base
from .alignment_history import latest_reference, RUN
from .alignment_sync import scope_id
from .version_inventory import observe, REGISTRY, _registry, _read, _check
from .contract_consolidation import encoded

STATES=('NOT_REQUIRED','UNKNOWN','BLOCKED','STATIC_DRIFT','MISSING_EVIDENCE','REVIEW_REQUIRED','OWNER_FAIL','READY_FOR_E2E')


def contract_state(contract):
    if any(f['status']=='UNAVAILABLE' for f in contract['files']+contract['copies']) or any(f['copy_status']=='UNAVAILABLE' for f in contract['copies']):return 'BLOCKED'
    if any(f['status']!='BYTES_MATCH_BASELINE' for f in contract['files']+contract['copies']) or any(f['copy_status']!='COPY_MATCHES_OWNER' for f in contract['copies']):return 'STATIC_DRIFT'
    if contract['version'] is None or contract['state']!='INDEXED':return 'UNKNOWN'
    return 'STATIC_MATCH_ONLY'


def context(flow,contract,positions,baseline):
    """Exact directed flow, owner + both endpoints, contract/copy bytes and rule baseline."""
    ids=sorted({contract['owner'],flow['source'],flow['target'],*(f['repo'] for f in contract['copies'])})
    if any(r not in positions or positions[r]['identity']!='MATCH' or positions[r]['dirty']!='CLEAN' or not positions[r]['revision'] for r in ids):return None
    return {'format':'koa.flow-evidence-context.v1','boundary_id':flow['id'],'boundary_sha256':flow['source_sha256'],'source':flow['source'],'target':flow['target'],'contract':contract['id'],'contract_version':contract['version'],'baseline':baseline,'participants':{r:positions[r] for r in ids},'files':contract['files'],'copies':contract['copies']}


def request_matches(item,contract):
    expected=[{k:f[k] for k in ('repo','path','expected_sha256','actual_sha256')} for f in contract['files']+contract['copies']]
    return item['kind']=='NATIVE_PROOF_REQUEST' and item['contract']==contract['id'] and item['version']==contract['version'] and item['owner']==contract['owner'] and sorted(item['files'],key=lambda f:(f['repo'],f['path']))==sorted(expected,key=lambda f:(f['repo'],f['path']))


def bound_return(root,row,ctx):
    """A17 verifies signature, exact archive, artifact bytes and request association.
    Additional A18 artifact binds the declared test result to the full flow context.
    """
    accepted=[x for x in row['returns'] if x['review']=='ACCEPT']
    if len(accepted)!=1:return False
    h=accepted[0]['sha256'];r,_,_=e.load_response(root,h)
    result=next(x for x in r['results'] if x['request_id']==row['request_id'])
    if r['revision']!=ctx['participants'][r['repo']]['revision']:return False
    if datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))>datetime.now(timezone.utc):return False
    raw=e.read(e.folder(root)/'returns'/(h+'.zip'));c.require(c.sha(raw)==h,'RETURN_INTEGRITY')
    try:
        artifact=c.parse(e.unpack(raw)['artifacts/'+result['artifact_sha256']]);c.shape(artifact,'format contexts report')
        return (artifact['format']=='koa.flow-test-attestation.v1' and isinstance(artifact['contexts'],list) and 0<len(artifact['contexts'])<=100 and all(c.hexhash(x) for x in artifact['contexts']) and len(set(artifact['contexts']))==len(artifact['contexts']) and digest(ctx) in artifact['contexts'] and isinstance(artifact['report'],str) and bool(artifact['report'].strip()))
    except (ValueError,KeyError,TypeError,AttributeError):return False


def flow_gate(root,flow,contracts,positions,baseline,packets,rows,invalid,reference_gaps=False):
    out={'id':flow['id'],'source':flow['source'],'target':flow['target'],'contract':None,'version':None,'state':'UNKNOWN','reason':'UNRESOLVED_PROFILE_OR_ENDPOINT','context':None,'context_sha256':None,'evidence':[]}
    def finish(state,reason):return out|{'state':state,'reason':reason}
    if flow['review'] in ('REJECTED','DEFERRED') or (flow['review']=='APPROVED' and flow['required'] is False):return finish('NOT_REQUIRED','INACTIVE_OR_OPTIONAL')
    if flow['review']!='APPROVED' or flow['required'] is not True:return finish('UNKNOWN','FLOW_NOT_APPROVED_REQUIRED')
    if flow['match_kind']!='EXACT_PROFILE_AND_ENDPOINTS' or len(flow['profile_candidates'])!=1 or not flow['source'] or not flow['target']:return out
    contract=contracts[flow['profile_candidates'][0]];out.update(contract=contract['id'],version=contract['version'])
    s=contract_state(contract)
    if s!='STATIC_MATCH_ONLY':return finish(s,'CONTRACT_INPUTS_NOT_CURRENT_OR_UNVERSIONED')
    ctx=context(flow,contract,positions,baseline)
    if not ctx:return finish('BLOCKED','PARTICIPANT_REVISION_OR_IDENTITY_UNVERIFIED')
    out.update(context=ctx,context_sha256=digest(ctx))
    # Canonical owner and BOTH actual endpoints must return exact native requests.
    required=sorted({contract['owner'],flow['source'],flow['target']})
    for repo in required:
        packet=packets.get(repo)
        ids=[i for i,v in e.request_items(packet[1]).items() if request_matches(v,contract)] if packet else []
        item={'repo':repo,'request_id':ids[0] if len(ids)==1 else None,'state':'MISSING','return_sha256':None}
        if len(ids)==1:
            row=rows.get((repo,ids[0]),{});status=row.get('status','MISSING');item['state']=status
            if status in ('ACCEPTED_PASS','ACCEPTED_FAIL'):
                if bound_return(root,row,ctx):item['return_sha256']=next(x['sha256'] for x in row['returns'] if x['review']=='ACCEPT')
                else:item['state']='CONTEXT_NOT_BOUND'
        out['evidence'].append(item)
    states={x['state'] for x in out['evidence']}
    if 'ACCEPTED_FAIL' in states:return finish('OWNER_FAIL','CONTEXT_BOUND_OWNER_FAILURE')
    # Any invalid return is deliberately conservative: cannot silently disregard a revoked/conflicting claim.
    if invalid:return finish('REVIEW_REQUIRED','INVALID_RETURNS_REQUIRE_REVIEW')
    if reference_gaps:return finish('REVIEW_REQUIRED','CATALOGUE_REFERENCE_DRIFT_OR_MISSING')
    if states=={'ACCEPTED_PASS'}:return finish('READY_FOR_E2E','INDEPENDENT_E2E_NOT_ESTABLISHED')
    if states-{'MISSING'}:return finish('REVIEW_REQUIRED','SIGNED_CONTEXT_OR_REVIEW_INCOMPLETE')
    return finish('MISSING_EVIDENCE','NATIVE_RETURNS_MISSING')


def scoped_invalid_returns(root,campaign_hash,invalid):
    """Do not let a revoked historical return in another campaign block this one.
    Only exclude archives with a matching immutable digest and a distinct registered campaign.
    Malformed/unscoped archives remain conservative blockers.
    """
    campaigns=set(e.list_hashes(root,'campaigns','.zip'));out=[]
    for entry in invalid:
        try:
            h=entry['return_sha256'];raw=e.read(e.folder(root)/'returns'/(h+'.zip'))
            if not c.hexhash(h) or c.sha(raw)!=h:raise ValueError('RETURN_INTEGRITY')
            claimed=c.parse(e.unpack(raw)['response.json'])['campaign_sha256']
            if claimed!=campaign_hash and claimed in campaigns:continue
        except (ValueError,OSError,KeyError,TypeError):pass
        out.append(entry)
    return out


def assess(root,campaign_hash=None,*,stop=None,progress=None):
    root=Path(root).resolve(strict=True); folder=root/REGISTRY
    # Fresh observation only on explicit request; never archive in the A9 automatic queue.
    ref=latest_reference(private_base(root)); result=observe(root,stop=stop,progress=progress)
    analysis=analyse(root,*result,reference=ref,stop=stop); inv,details,deps,report,extra=_checked(result,analysis)
    entries,sources=_registry(root,folder);repos={rid:root/p for rid,_,p in entries}
    c.require(set(repos)=={r['repo_id'] for r in details['repositories']},'REGISTRY_SCOPE_CHANGED')
    for s in inv['sources']:
        c.require(c.sha(_read(root,root/s['locator']))==s['sha256'],'INVENTORY_INPUT_CHANGED')
    obs=c.observe(root); mapping,graph=d.aliases(entries,root,folder); policy,_,logical=d.load_policy(root,folder,repos)
    c.require(policy is not None,'DISCOVERY_POLICY_REQUIRED')
    _,pairs=d.matrix(obs,mapping,logical)
    hist=extra['historical_flows'];labels={f['boundary_key']:(f.get('source_label'),f.get('target_label'),f.get('contract')) for f in hist}
    flows=d.reconcile_history(hist,labels,mapping,logical,pairs)
    versions={r:set() for r in repos}
    for component in inv['components']:
        v=(component['positions']['local'] or {}).get('version')
        if v:versions[component['repo_id']].add(v)
    positions={r['repo_id']:{'revision':r['git']['revision'],'identity':r['git']['identity'],'dirty':r['git']['dirty'],'versions':sorted(versions[r['repo_id']])} for r in details['repositories']}
    baseline={'catalog_sha256':obs['catalog_sha256'],'policy_sha256':c.sha(policy),'graph_sha256':c.sha(graph) if graph else None,'registry_sources':{s['locator']:s['sha256'] for s in sources},'rule_revision':report['rule_revision'],'review_source':{k:v for k,v in extra['review_source'].items() if k!='observed_at'} if extra['review_source'] else None}
    packets={};rows={};invalid=[]
    if campaign_hash:
        packets=e.get_campaign(root,campaign_hash); m=e.matrix(root,campaign_hash,recheck=True);rows={(r['repo'],r['request_id']):r for r in m['rows']};invalid=scoped_invalid_returns(root,campaign_hash,m['invalid_returns'])
    contracts={r['id']:r for r in obs['contracts']};gates=[];reference_gaps=[f for f in obs['references'] if f['status']!='BYTES_MATCH_BASELINE']
    for f in flows:
        _check(stop);gates.append(flow_gate(root,f,contracts,positions,baseline,packets,rows,invalid,bool(reference_gaps)))
    repo_of={r['id']:r['repo_id'] for r in inv['components']};static={r['edge_id']:r for r in report['results']}; edges=[]
    eligible=[]
    for edge in deps['edges']:
        eid=edge['edge_id'];info=extra['observations'][eid];r=static[eid];p=repo_of[edge['provider']];q=repo_of[edge['consumer']]
        approved=edge['review']=='APPROVED' and edge['required'] is True and not info.get('contextual') and not info.get('ambiguous_declaration')
        if approved:eligible.append(edge)
        state='NOT_REQUIRED' if edge['review'] in ('REJECTED','DEFERRED') or edge['required'] is False else 'UNKNOWN' if not approved else {'MISALIGNED':'STATIC_DRIFT','BLOCKED':'BLOCKED','REVALIDATE':'MISSING_EVIDENCE'}.get(r['status'],'UNKNOWN')
        edges.append({'id':eid,'provider':p,'consumer':q,'review':edge['review'],'required':edge['required'],'static_status':r['status'],'state':state,'reason':'DEPENDENCY_PROOF_POLICY_SEPARATE_A7','reasons':r['reasons']})
    seeds=set(extra['changes'])|{r for r,p in positions.items() if p['dirty']=='DIRTY'}|{r['consumer'] for r in edges if r['state']=='STATIC_DRIFT'}
    for contract in contracts.values():
        if contract_state(contract)=='STATIC_DRIFT':seeds.add(contract['owner'])
    impact=propagation(eligible,seeds,repo_of)
    # Verify the complete catalogue and registered source bytes again after reviewing returns.
    after=c.observe(root);c.require(all(after[k]==obs[k] for k in ('catalog_sha256','contracts','references')),'CATALOG_CHANGED_DURING_ASSESSMENT')
    c.require(_read(root,folder/'contract-discovery-policy.v1.json',d.MAX_BYTES)==policy,'POLICY_CHANGED')
    if graph is not None:c.require(_read(root,folder/'graph-registry.v1.json',d.MAX_BYTES)==graph,'GRAPH_CHANGED')
    for s in sources:c.require(c.sha(_read(root,root/s['locator']))==s['sha256'],'REGISTRY_CHANGED')
    from .alignment_analysis import TOOL
    from .boundary_registry import FILENAME
    if hist:c.require(all(f['source_sha256']==c.sha(_read(TOOL,TOOL/FILENAME,6_000_000)) for f in hist),'BOUNDARY_CHANGED')
    if extra['review_source']:c.require(c.sha(_read(TOOL,TOOL/extra['review_source']['locator'],2_000_000))==extra['review_source']['sha256'],'DEPENDENCY_REVIEW_CHANGED')
    # Recheck all context participants. Git status is a point-in-time assertion, not a lock.
    participants={rid for g in gates if g['context'] for rid in g['context']['participants']}
    for rid in sorted(participants):
        _check(stop);git,_=e.registered_git(root,repos[rid],None)
        c.require(all(git.get(k)==positions[rid][k] for k in ('revision','identity','dirty')),'PARTICIPANT_CHANGED_DURING_ASSESSMENT')
    now=datetime.now(timezone.utc).isoformat();return {'format':'koa.qualification-readiness.v1','classification':'PRIVATE','qualification':'NOT_EVALUATED','coverage':'PARTIAL','scope':scope_id(root),'run_id':inv['run_id'],'as_of':now,'campaign_sha256':campaign_hash,'inventory_sha256':digest(inv),'report_sha256':digest(report),'baseline':baseline,'repositories':positions,'contracts':[{'id':r['id'],'owner':r['owner'],'version':r['version'],'state':contract_state(r)} for r in contracts.values()],'dependencies':edges,'flows':gates,'potential_impacts':impact,'coverage_gaps':{'inventory':[{"repo":r['repo_id'],"coverage":r['coverage'],"codes":sorted({v['code'] for v in r['gaps']})} for r in details['repositories'] if r['gaps'] or r['coverage'] in ('UNKNOWN','MISSING')],'analysis':extra['gaps'],'catalogue_references':reference_gaps},'invalid_return_count':len(invalid),'limits':['POINT_IN_TIME','PARTIAL_CATALOGUE','NO_INDEPENDENT_E2E','NO_A7_PROOF_PROMOTION','NO_GLOBAL_QUALIFICATION']}


def export(root,data):
    c.require(data['scope']==scope_id(root) and data['format']=='koa.qualification-readiness.v1' and RUN.fullmatch(data['run_id']),'ASSESSMENT_SCOPE')
    return e.put(private_base(root)/'qualification-readiness'/(data['run_id']+'.json'),encoded(data))
