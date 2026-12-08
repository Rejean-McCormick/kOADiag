"""A12 explicit independent consent; archive one discovery per new inventory.
A9 and A11 consent is not permission to transfer newly discovered paths.
"""
from pathlib import Path
import os,json
from . import alignment_sync as bridge
from . import contract_sync
from .contract_catalog import latest_inventory
from .contract_discovery import collect
from .alignment_qualification import private_base
from .alignment_operations import _plain
from .alignment_history import RUN


def authorized(root):
    cfg=bridge.settings(root);p=_plain(private_base(root)/'discovery-sync.json')
    return bool(cfg['enabled'] and contract_sync.authorized(root) and p.is_file() and json.loads(p.read_text(encoding='utf-8'))=={'format':'koa.contract-discovery-consent.v1','audit_root':cfg['audit_root']})


def configure(root,enabled):
    p=_plain(private_base(root)/'discovery-sync.json')
    if not enabled:p.unlink(missing_ok=True);return
    cfg=bridge.settings(root)
    if not contract_sync.authorized(root):raise ValueError('ENABLE_A11_FIRST')
    bridge.check_importer(cfg['audit_root']);bridge.atomic(p,{'format':'koa.contract-discovery-consent.v1','audit_root':cfg['audit_root']})


def sync(root):
    if not authorized(root):return {'enabled':False}
    cfg=bridge.settings(root);base=private_base(root);q=_plain(base/'discovery-observations');q.mkdir(parents=True,exist_ok=True);acks=_plain(base/'discovery-acks');acks.mkdir(parents=True,exist_ok=True)
    latest=latest_inventory(root)
    if latest:
        path=_plain(q/(latest+'.json'))
        if not path.exists():
            data,dossier=collect(root,linked_run=latest)
            if not authorized(root) or bridge.settings(root)!=cfg:return {'enabled':False}
            # Dossier remains local. Never transfer raw contract content or evidence requests.
            bridge.atomic(_plain(base/'discovery-reviews'/(data['run_id']+'.json')),dossier)
            bridge.atomic(path,data)
    sent=errors=0;pending=[]
    for path in sorted(q.glob('*.json')):
        if not RUN.fullmatch(path.stem):continue
        try:
            data=json.loads(_plain(path).read_text(encoding='utf-8'));expected=bridge.sha(bridge.canonical(data));ack=_plain(acks/path.name)
            if data.get('linked_inventory_run')!=path.stem or data.get('scope')!=bridge.scope_id(root) or not RUN.fullmatch(data.get('run_id','')):raise ValueError('DISCOVERY_QUEUE_SCOPE')
            if ack.is_file():
                a=json.loads(ack.read_text(encoding='utf-8'));dest=_plain(Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share')/'kOA-GitHub-Audit'/'alignment-observatory'/'discovery-records'/data['scope']/(data['run_id']+'.json'))
                if a.get('sha256')==expected and dest.is_file():
                    r=json.loads(dest.read_text(encoding='utf-8'))
                    if r.get('sha256')==expected==bridge.sha(bridge.canonical(r['data'])):continue
            pending.append((data,ack))
        except (OSError,ValueError,KeyError,TypeError):errors+=1
    for data,ack in pending[:5]:
        if not authorized(root) or bridge.settings(root)!=cfg:break
        try:bridge.atomic(ack,bridge.send(root,cfg['audit_root'],data,command='discovery-import'));sent+=1
        except (OSError,ValueError,RuntimeError,KeyError,TypeError):errors+=1
    return {'enabled':True,'sent':sent,'pending':len(pending)-sent,'errors':errors,'linked_inventory_run':latest}
