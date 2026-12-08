"""A18 minimum private projection. Only invoked by explicit operator transfer."""
from collections import Counter
from . import alignment_sync as bridge
from .contract_catalog import require
from .qualification_gate import STATES


def projection(root,data):
    require(data['format']=='koa.qualification-readiness.v1' and data['scope']==bridge.scope_id(root) and data['qualification']=='NOT_EVALUATED' and data['coverage']=='PARTIAL','ASSESSMENT_SCOPE')
    repos=[{'repo':rid,'versions':[v for v in r['versions'] if bridge.VER.fullmatch(v)],'revision':r['revision'],'dirty':r['dirty']} for rid,r in sorted(data['repositories'].items())]
    flows=[{'source':r['source'],'target':r['target'],'state':r['state']} for r in data['flows']]
    edges=[{'provider':r['provider'],'consumer':r['consumer'],'state':r['state']} for r in data['dependencies']]
    require(all(r['state'] in STATES for r in flows+edges),'INVALID_GATE_STATE')
    return {'format':'koa.qualification-readiness-projection.v1','classification':'PRIVATE','qualification':'NOT_EVALUATED','coverage':'PARTIAL','scope':data['scope'],'run_id':data['run_id'],'as_of':data['as_of'],'repositories':repos,'flows':flows,'dependencies':edges,'contract_states':dict(Counter(r['state'] for r in data['contracts'])),'potential_impact_count':len(data['potential_impacts'])}


def transfer(root,data):
    cfg=bridge.settings(root);require(cfg['enabled'],'PRIVATE_AUDIT_TRANSFER_DISABLED')
    return bridge.send(root,cfg['audit_root'],projection(root,data),command='qualification-import')
