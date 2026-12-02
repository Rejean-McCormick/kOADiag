"""Separate consent and durable queue for A11 contract metadata (not historical backfill)."""
from pathlib import Path
import json
from . import alignment_sync as bridge
from .contract_catalog import observe, latest_inventory, summary
from .alignment_qualification import private_base
from .alignment_operations import _plain
from .alignment_history import RUN


def authorized(root):
    cfg=bridge.settings(root); path=_plain(private_base(root)/'contract-sync.json')
    if not cfg['enabled'] or not path.is_file(): return False
    return json.loads(path.read_text(encoding='utf-8'))=={'format':'koa.contract-sync-consent.v1','audit_root':cfg['audit_root']}

def configure(root,enabled):
    path=_plain(private_base(root)/'contract-sync.json')
    if not enabled: path.unlink(missing_ok=True); return
    cfg=bridge.settings(root)
    if not cfg['enabled']:raise ValueError('ENABLE_A9_FIRST')
    bridge.check_importer(cfg['audit_root'])
    bridge.atomic(path,{'format':'koa.contract-sync-consent.v1','audit_root':cfg['audit_root']})

def sync(root):
    if not authorized(root):return {'enabled':False}
    cfg=bridge.settings(root); base=private_base(root); q=_plain(base/'contract-observations'); q.mkdir(parents=True,exist_ok=True)
    acks=_plain(base/'contract-acks'); acks.mkdir(parents=True,exist_ok=True)
    latest=latest_inventory(root)
    if latest:
        path=_plain(q/(latest+'.json'))
        if not path.exists(): bridge.atomic(path,observe(root,linked_run=latest))
    sent=errors=0; pending=[]
    for path in sorted(q.glob('*.json')):
        if not RUN.fullmatch(path.stem):continue
        try:
            data=json.loads(_plain(path).read_text(encoding='utf-8')); expected=bridge.sha(bridge.canonical(data)); ack=_plain(acks/path.name)
            if data.get('linked_inventory_run')!=path.stem or data.get('scope')!=bridge.scope_id(root):raise ValueError('CONTRACT_QUEUE_SCOPE')
            if ack.exists():
                a=json.loads(ack.read_text(encoding='utf-8'))
                dest=_plain(Path(__import__('os').environ.get('LOCALAPPDATA') or Path.home()/'.local/share')/'kOA-GitHub-Audit'/'alignment-observatory'/'contract-records'/data['scope']/(data['run_id']+'.json'))
                if a.get('sha256')==expected and dest.is_file():
                    record=json.loads(dest.read_text(encoding='utf-8'))
                    if record.get('sha256')==expected==bridge.sha(bridge.canonical(record['data'])):continue
            pending.append((path,data,ack))
        except (OSError,ValueError,KeyError,TypeError):errors+=1
    for path,data,ack in pending[:5]:
        if not authorized(root) or bridge.settings(root)!=cfg:break
        try:
            response=bridge.send(root,cfg['audit_root'],data,command='contracts-import'); bridge.atomic(ack,response); sent+=1
        except (OSError,ValueError,RuntimeError,KeyError,TypeError): errors+=1
    return {'enabled':True,'sent':sent,'pending':len(pending)-sent,'errors':errors,'linked_inventory_run':latest}
