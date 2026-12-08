"""A19: explicit scenario planning, never execute a command from a report or qualify.
The local boundary review is authoritative for inclusion; the fixed routing table
only describes known owner kit access, not new obligations or proof policies.
"""
from datetime import datetime, timezone
from pathlib import Path
from . import boundary_registry as b, contract_catalog as c, ik_e2e
from .alignment_analysis import digest
from .alignment_qualification import private_base
from .alignment_sync import scope_id
from .owner_evidence import put
from .contract_consolidation import encoded
from .version_inventory import _read, _registry, REGISTRY

ROUTES = {
    ('Konnaxion', 'Orgo', 'governance.decision.execute/1.0.0'): 'IK_ROUNDTRIP',
    ('Orgo', 'Konnaxion', 'accountability.impact.publish/1.0.0'): 'IK_ROUNDTRIP',
    ('EncyKlopedia', 'Daat', ''): 'KNOWLEDGE_HANDOFF',
    ('Daat', 'Kristal-Framework', ''): 'KNOWLEDGE_PROJECTION',
}
IK_KEYS = {b.key_for(*k) for k,v in ROUTES.items() if v == 'IK_ROUNDTRIP'}
REQUIREMENTS = ('EXACT_DIRECTED_CONTRACT_AND_REVISIONS', 'CURRENT_OWNER_EVIDENCE',
                'APPROVED_POSITIVE_AND_NEGATIVE_SCENARIOS', 'ISOLATED_SYNTHETIC_DATA',
                'RUNNING_ARTIFACT_IDENTITY', 'INDEPENDENT_OBSERVED_OUTCOMES',
                'POST_RUN_CONTEXT_RECHECK', 'EXPLICIT_ACCEPTANCE_POLICY')


def plan(root, tool, assessment=None):
    root=Path(root).resolve(strict=True);tool=Path(tool).resolve(strict=True)
    entries, sources = _registry(root, root/REGISTRY)
    repos={rid:rel for rid,_,rel in entries}
    raw=_read(tool,tool/b.FILENAME,6_000_000)
    reviewed=b.read(tool)
    c.require(_read(tool,tool/b.FILENAME,6_000_000)==raw,'BOUNDARY_CHANGED')
    boundary_sha=c.sha(raw); scope=scope_id(root)
    flows={}
    if assessment is not None:
        c.require(assessment.get('format')=='koa.qualification-readiness.v1' and assessment.get('scope')==scope and assessment.get('qualification')=='NOT_EVALUATED','ASSESSMENT_SCOPE')
        for f in assessment['flows']:
            c.require(f['id'] not in flows,'DUPLICATE_FLOW')
            flows[f['id']]=f
    # Exact known kit paths are additionally checked against registered owner locations.
    kit_paths = {'Konnaxion':ik_e2e.KONNAXION_DIR,'Orgo':ik_e2e.ORGO_DIR}
    kit_owners = {name:[rid for rid,rel in repos.items() if rid.split('/')[-1]==name and rel==path] for name,path in kit_paths.items()}
    owner_paths_ok=all(len(ids)==1 for ids in kit_owners.values())
    try:
        kit_sha=c.sha(_read(root,root/ik_e2e.OFFICIAL_SCRIPT,2_000_000)) if owner_paths_ok else None
    except (OSError,ValueError):kit_sha=None
    rows=[]
    for r in reviewed['relations']:
        if r['review_status']!='APPROVED' or r['required'] is not True:continue
        key=(r.get('source_repo'),r.get('target_repo'),r.get('contract'))
        bid=r['boundary_key'];c.require(all(isinstance(v,str) for v in key) and bid==b.key_for(*key),'BOUNDARY_IDENTITY_CHANGED')
        scenario=ROUTES.get(key,'UNMAPPED_REQUIRED_FLOW')
        f=flows.get(bid);ctx=f.get('context') if f else None
        linked=bool(ctx and ctx.get('boundary_id')==bid and ctx.get('boundary_sha256')==boundary_sha and digest(ctx)==f.get('context_sha256'))
        if scenario=='IK_ROUNDTRIP':
            status='OWNER_KIT_AVAILABLE' if kit_sha else 'OWNER_KIT_UNAVAILABLE'
        else:status='OWNER_SCENARIO_REQUIRED'
        rows.append({'boundary_id':bid,'source_label':key[0],'target_label':key[1],'contract_label':key[2] or None,
                     'scenario':scenario,'route_status':status,'readiness_at_assessment':f['state'] if linked else 'UNVERIFIED',
                     'context_sha256':f['context_sha256'] if linked else None,
                     'requirements':list(REQUIREMENTS),'qualification':'NOT_EVALUATED'})
    for s in sources:c.require(c.sha(_read(root,root/s['locator']))==s['sha256'],'REGISTRY_CHANGED')
    c.require(_read(tool,tool/b.FILENAME,6_000_000)==raw,'BOUNDARY_CHANGED')
    # Roundtrip shortcut is not authorized by a single directed review alone.
    active={r['boundary_id'] for r in rows}
    return {'format':'koa.e2e-scenario-plan.a19.v1','classification':'PRIVATE','scope':scope,
            'as_of':datetime.now(timezone.utc).isoformat(),'boundary_sha256':boundary_sha,
            'assessment_run':assessment['run_id'] if assessment else None,
            'assessment_as_of':assessment['as_of'] if assessment else None,
            'kit_sha256':kit_sha,'ik_route_available':bool(kit_sha and IK_KEYS<=active),
            'scenarios':rows,'qualification':'NOT_EVALUATED',
            'limits':['PLAN_ONLY','DATED_READINESS_NOT_RECHECKED','NO_DEPLOYMENT_BINDING','NO_INDEPENDENT_E2E_ACCEPTANCE','NO_GREEN','NO_AUDIT_TRANSFER']}


def export(root, data):
    c.require(data.get('format')=='koa.e2e-scenario-plan.a19.v1' and data.get('scope')==scope_id(root) and data.get('qualification')=='NOT_EVALUATED','PLAN_SCOPE')
    raw=encoded(data)
    return put(private_base(root)/'e2e-scenario-plans'/(c.sha(raw)+'.json'),raw)
