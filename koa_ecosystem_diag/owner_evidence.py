"""A17: private signed owner returns; no execution, adoption or qualification.
All input is data. Trust is locally pinned by an operator, not inferred from a ZIP.
"""
from __future__ import annotations
import io, os, re, stat, zipfile, tempfile
from pathlib import Path
from datetime import datetime, timezone
from . import contract_catalog as c
from .contract_consolidation import encoded
from .alignment_operations import _plain
from .alignment_qualification import private_base
from .version_inventory import REGISTRY, _read, _registry, _git
from .revisions import COMMIT

MAX_ZIP=32_000_000
MAX_TOTAL=64_000_000
MAX_FILE=8_000_000
MAX_ENTRIES=512
FORMAT='koa.owner-evidence-response.v1'


def read(path, limit=MAX_ZIP):
    p=_plain(path)
    c.require(p.is_file(),'FILE_REQUIRED')
    return _read(p.parent,p,limit)


def unpack(raw):
    c.require(len(raw)<=MAX_ZIP,'ZIP_SIZE')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist(); names=set(); total=0; data={}
            c.require(0<len(infos)<=MAX_ENTRIES,'ZIP_ENTRY_LIMIT')
            for i in infos:
                n=i.filename;c.relative(n)
                mode=(i.external_attr>>16)&0o170000
                c.require(n==i.orig_filename and n.casefold() not in names and not i.is_dir() and mode in (0,stat.S_IFREG) and not i.flag_bits&1 and i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),'ZIP_ENTRY_INVALID')
                names.add(n.casefold()); total+=i.file_size
                c.require(i.file_size<=MAX_FILE and total<=MAX_TOTAL,'ZIP_EXPANSION_LIMIT')
                with z.open(i) as f: b=f.read(i.file_size+1)
                c.require(len(b)==i.file_size,'ZIP_SIZE_MISMATCH');data[n]=b
            return data
    except (zipfile.BadZipFile,NotImplementedError,RuntimeError) as e:raise ValueError('ZIP_INVALID') from e


def repo_map(root):
    r=_plain(root).resolve(strict=True);entries,_=_registry(r,r/REGISTRY)
    return r,{rid:r/p for rid,_,p in entries}


def registered_git(root,repo,stop):
    """Resolve raw Git origin against the exact current C0 registry entry."""
    root,repos=repo_map(root);repo=_plain(repo).resolve()
    matches=[rid for rid,path in repos.items() if path==repo]
    c.require(len(matches)==1,'REGISTERED_REPO_REQUIRED')
    git,warnings=_git(root,repo,stop);origin=git.pop('_origin_id',None)
    git['identity']='MATCH' if isinstance(origin,str) and origin.casefold()==matches[0].casefold() else 'MISMATCH' if origin else 'UNKNOWN'
    return git,warnings


def baseline(root):
    root,repos=repo_map(root)
    return c.sha(_read(root,root/REGISTRY/'contract-registry.v1.json',4_000_000)),c.sha(_read(root,root/REGISTRY/'contract-discovery-policy.v1.json',4_000_000)),repos


def request_items(packet):
    """Stable IDs bind the complete request, not just a contract name."""
    task=packet['task'];rows=list(task['requests'])
    for g in packet['candidate_groups']:
        for f in g['members']:
            c.require(f['repo']==task['repo'] and f['sha256']==g['sha256'],'CANDIDATE_SCOPE');c.relative(f['path'])
            rows.append({'kind':'DISCOVERED_FILE','path':f['path'],'sha256':f['sha256']})
    for gap in task['gap_codes']:rows.append({'kind':'COVERAGE_GAP','code':gap})
    items={c.sha(encoded(i)):i for i in rows}
    c.require(len(items)==len(rows) and len(items)<=5000,'REQUEST_DUPLICATE_OR_LIMIT')
    return items


def campaign(raw,root):
    files=unpack(raw);m=c.parse(files['MANIFEST.json']);c.shape(m,'format classification qualification source_run source_as_of owners files')
    c.require(m['format']=='koa.consolidation-campaign.v1' and m['classification']=='PRIVATE_REVIEW_REQUIRED' and m['qualification']=='NOT_EVALUATED','CAMPAIGN_FORMAT')
    c.require(set(files)=={'MANIFEST.json',*m['files']} and all(c.sha(files[n])==h for n,h in m['files'].items()),'CAMPAIGN_INTEGRITY')
    _,repos=repo_map(root);packets={};expected={'MANIFEST.json'}
    if 'consolidation.json' in files:
        p=c.parse(files['consolidation.json']);scope=c.sha(os.path.normcase(str(Path(root).resolve())).encode())
        c.require(p['scope']==scope and p['source_run']==m['source_run'],'CAMPAIGN_SCOPE');expected.add('consolidation.json')
    for entry in m['owners']:
        c.shape(entry,'repo packet mandate');rid=entry['repo'];c.require(c.rid(rid) and rid not in packets,'CAMPAIGN_OWNER')
        stem='owners/'+c.sha(rid.encode())[:24];c.require(entry['packet']==stem+'.json' and entry['mandate']==stem+'.md','CAMPAIGN_PATH')
        p=c.parse(files[entry['packet']]);c.shape(p,'format classification qualification source_run source_as_of catalog_sha256 policy_sha256 dossier_sha256 task candidate_groups historical_review')
        c.require(p['format']=='koa.owner-consolidation-request.v1' and p['classification']=='PRIVATE_REVIEW_REQUIRED' and p['qualification']=='NOT_EVALUATED' and p['source_run']==m['source_run'] and p['source_as_of']==m['source_as_of'] and p['task']['repo']==rid,'PACKET_SCOPE')
        c.require(c.hexhash(p['catalog_sha256']) and c.hexhash(p['policy_sha256']) and c.hexhash(p['dossier_sha256']),'PACKET_DIGEST')
        request_items(p);packets[rid]=(c.sha(files[entry['packet']]),p);expected.update((entry['packet'],entry['mandate']))
    c.require(bool(packets) and set(files)==expected,'CAMPAIGN_FILE_SET')
    return packets


def folder(root):
    return _plain(private_base(root)/'owner-evidence-a17')


def put(path,raw):
    """Exclusive immutable object; same bytes are idempotent, no replacement."""
    p=_plain(path);p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():c.require(read(p)==raw,'LOCAL_RECORD_CONFLICT');return p
    fd,tmp=tempfile.mkstemp(prefix='.a17-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        # hard link is atomic and cannot overwrite an existing record; fail closed if unsupported
        try:os.link(tmp,p)
        except FileExistsError:c.require(read(p)==raw,'LOCAL_RECORD_CONFLICT')
    finally:Path(tmp).unlink(missing_ok=True)
    return p


def register_campaign(root,path,approved_sha256):
    raw=read(path);h=c.sha(raw);c.require(h==approved_sha256,'CAMPAIGN_APPROVAL_REQUIRED');campaign(raw,root)
    return put(folder(root)/'campaigns'/(h+'.zip'),raw)


def get_campaign(root,h):
    c.require(c.hexhash(h),'CAMPAIGN_HASH');raw=read(folder(root)/'campaigns'/(h+'.zip'));c.require(c.sha(raw)==h,'CAMPAIGN_INTEGRITY');return campaign(raw,root)


def key_path(root,repo,fingerprint):
    c.require(c.rid(repo) and c.hexhash(fingerprint),'KEY_ID');return folder(root)/'keys'/c.sha(repo.encode())/(fingerprint+'.json')


def enroll(root,repo,public_hex,approved_fingerprint):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    _,repos=repo_map(root);c.require(repo in repos and isinstance(public_hex,str) and re.fullmatch('[0-9a-f]{64}',public_hex),'KEY_INPUT')
    raw=bytes.fromhex(public_hex);Ed25519PublicKey.from_public_bytes(raw);h=c.sha(raw);c.require(h==approved_fingerprint,'KEY_APPROVAL_REQUIRED')
    p=key_path(root,repo,h);c.require(not p.with_suffix('.revoked').exists(),'KEY_REVOKED')
    return put(p,encoded({'repo':repo,'public_key':public_hex,'fingerprint':h}))


def revoke(root,repo,h):
    p=key_path(root,repo,h);c.require(p.is_file(),'KEY_UNKNOWN');return put(p.with_suffix('.revoked'),b'REVOKED\n')


def verify_signature(root,repo,fingerprint,raw,sig):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    p=key_path(root,repo,fingerprint);c.require(p.is_file() and not _plain(p.with_suffix('.revoked')).exists(),'KEY_NOT_TRUSTED')
    k=c.parse(read(p));c.shape(k,'repo public_key fingerprint');pub=bytes.fromhex(k['public_key']);c.require(k['repo']==repo and k['fingerprint']==fingerprint and c.sha(pub)==fingerprint and len(sig)==64,'KEY_OR_SIGNATURE_INVALID')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,raw)
    except InvalidSignature as e:raise ValueError('SIGNATURE_INVALID') from e


def validate_response(root,raw):
    files=unpack(raw);body=files['response.json'];r=c.parse(body);c.shape(r,'format campaign_sha256 packet_sha256 repo key_fingerprint revision created_at environment_sha256 results artifacts')
    c.require(r['format']==FORMAT and c.rid(r['repo']) and c.hexhash(r['packet_sha256']) and c.hexhash(r['key_fingerprint']) and isinstance(r['revision'],str) and COMMIT.fullmatch(r['revision']),'RESPONSE_FORMAT')
    stamp=datetime.fromisoformat(r['created_at'].replace('Z','+00:00'));c.require(stamp.tzinfo is not None,'TIMESTAMP_REQUIRED')
    packets=get_campaign(root,r['campaign_sha256']);c.require(r['repo'] in packets,'RESPONSE_OWNER');ph,p=packets[r['repo']];c.require(ph==r['packet_sha256'],'PACKET_MISMATCH')
    verify_signature(root,r['repo'],r['key_fingerprint'],body,files['signature.ed25519'])
    c.require(isinstance(r['artifacts'],dict) and len(r['artifacts'])<=MAX_ENTRIES-2,'ARTIFACT_LIMIT')
    c.require(set(files)=={'response.json','signature.ed25519',*r['artifacts']},'RESPONSE_FILE_SET')
    for n,h in r['artifacts'].items():c.require(c.hexhash(h) and n=='artifacts/'+h and c.sha(files[n])==h,'ARTIFACT_INTEGRITY')
    hashes=set(r['artifacts'].values());c.require(r['environment_sha256'] in hashes,'ENVIRONMENT_MISSING');used={r['environment_sha256']}
    items=request_items(p);seen=set();c.require(isinstance(r['results'],list) and 0<len(r['results'])<=len(items),'RESULT_LIMIT')
    for result in r['results']:
        c.shape(result,'request_id verdict note tests artifact_sha256');i=result['request_id'];c.require(i in items and i not in seen,'RESULT_REQUEST');seen.add(i)
        c.require(isinstance(result['note'],str) and 0<len(result['note'])<=8000 and result['artifact_sha256'] in hashes,'RESULT_NOTE_OR_ARTIFACT');used.add(result['artifact_sha256'])
        tests=result['tests'];c.require(isinstance(tests,list) and len(tests)<=100,'TEST_LIMIT')
        if items[i]['kind']=='NATIVE_PROOF_REQUEST':
            c.require(result['verdict'] in ('PASS','FAIL','BLOCKED','ERROR','SKIP','PARTIAL'),'NATIVE_VERDICT');pol=set();ids=set()
            for t in tests:
                c.shape(t,'id polarity verdict path test_sha256 log_sha256');c.relative(t['path']);c.require(c.token(t['id']) and t['id'] not in ids and t['polarity'] in ('POSITIVE','NEGATIVE') and t['verdict'] in ('PASS','FAIL','BLOCKED','ERROR','SKIP') and c.hexhash(t['test_sha256']) and t['log_sha256'] in hashes,'TEST_RECORD');ids.add(t['id']);pol.add(t['polarity']);used.add(t['log_sha256'])
            if result['verdict']=='PASS':c.require(pol=={'POSITIVE','NEGATIVE'} and all(t['verdict']=='PASS' for t in tests),'POSITIVE_NEGATIVE_REQUIRED')
        else:c.require(result['verdict'] in ('REVIEWED','BLOCKED','DEFERRED') and not tests,'REVIEW_VERDICT')
    c.require(used==hashes,'UNREFERENCED_ARTIFACT');return r,p,items


def import_response(root,path):
    raw=read(path);r,_,_=validate_response(root,raw);h=c.sha(raw)
    return put(folder(root)/'returns'/(h+'.zip'),raw),r


def load_response(root,h):
    c.require(c.hexhash(h),'RESPONSE_HASH');raw=read(folder(root)/'returns'/(h+'.zip'));c.require(c.sha(raw)==h,'RETURN_INTEGRITY');return validate_response(root,raw)


def freshness(root,r,p,items, *, git_reader=registered_git):
    """Explicit recheck only. Clean local signer revision and exact requested bytes.
    Counterparty revisions and actual execution are NOT established by this check.
    """
    cat,policy,repos=baseline(root);root=Path(root).resolve()
    if r['repo'] not in repos:return 'OWNER_NOT_REGISTERED'
    repo=repos[r['repo']]
    if (cat,policy)!=(p['catalog_sha256'],p['policy_sha256']):return 'BASELINE_CHANGED'
    if not p['task']['revision_context']:return 'MANDATE_REVISION_UNKNOWN'
    if p['task']['revision_context']!=r['revision']:return 'MANDATE_REVISION_CHANGED'
    def clean():
        g,_=git_reader(root,repo,None);return g.get('identity')=='MATCH' and g.get('dirty')=='CLEAN' and g.get('revision')==r['revision']
    if not clean():return 'CHECKOUT_UNVERIFIED_OR_CHANGED'
    try:
        for v in r['results']:
            i=items[v['request_id']]; checks=[]
            if i['kind']=='NATIVE_PROOF_REQUEST':checks=[(f['repo'],f['path'],f['actual_sha256']) for f in i['files']]
            elif i['kind']=='DISCOVERED_FILE':checks=[(r['repo'],i['path'],i['sha256'])]
            checks.extend((r['repo'],t['path'],t['test_sha256']) for t in v['tests'])
            for rid,path,h in checks:
                c.relative(path)
                if rid not in repos or not c.hexhash(h):return 'INPUT_CHANGED_OR_UNAVAILABLE'
                target=repos[rid]/path
                if any(other!=rid and op.is_relative_to(repos[rid]) and target.is_relative_to(op) for other,op in repos.items()):return 'NESTED_OWNER_INPUT_REFUSED'
                if c.sha(_read(root,target,MAX_FILE))!=h:return 'INPUT_CHANGED_OR_UNAVAILABLE'
    except (OSError,ValueError):return 'INPUT_CHANGED_OR_UNAVAILABLE'
    if not clean() or baseline(root)[:2]!=(cat,policy):return 'CHECKOUT_OR_BASELINE_CHANGED'
    return 'MATCHED_LOCAL_INPUTS'


def review(root,h,decision,note, *, git_reader=registered_git):
    c.require(decision in ('ACCEPT','REJECT') and isinstance(note,str) and 0<len(note.strip())<=8000,'REVIEW_REQUIRED')
    r,p,items=load_response(root,h);state=freshness(root,r,p,items,git_reader=git_reader) if decision=='ACCEPT' else 'NOT_CHECKED'
    c.require(decision=='REJECT' or state=='MATCHED_LOCAL_INPUTS','REVIEW_REFUSED_'+state)
    record={'format':'koa.owner-evidence-review.v1','return_sha256':h,'decision':decision,'note':note,'reviewed_at':datetime.now(timezone.utc).isoformat(),'qualification':'NOT_EVALUATED','freshness_at_review':state}
    dest=folder(root)/'reviews'/(h+'.json');c.require(not dest.exists(),'ALREADY_REVIEWED');return put(dest,encoded(record))


def matrix(root,campaign_hash, *, recheck=False,git_reader=registered_git):
    packets=get_campaign(root,campaign_hash);rows={};_,registered=repo_map(root)
    for repo,(_,p) in packets.items():
        for i,item in request_items(p).items():rows[repo,i]={'repo':repo,'request_id':i,'kind':item['kind'],'subject':item.get('contract',item.get('path',item.get('boundary_id',item.get('code','')))),'returns':[],'status':'MISSING' if repo in registered else 'OWNER_NOT_REGISTERED'}
    returns=_plain(folder(root)/'returns');invalid=[]
    for f in sorted(returns.glob('*.zip')) if returns.is_dir() else []:
        try:
            r,p,items=load_response(root,f.stem)
            if r['campaign_sha256']!=campaign_hash:continue
            rp=_plain(folder(root)/'reviews'/(f.stem+'.json'));rec=c.parse(read(rp)) if rp.exists() else None
            if rec:c.shape(rec,'format return_sha256 decision note reviewed_at qualification freshness_at_review');c.require(rec['format']=='koa.owner-evidence-review.v1' and rec['return_sha256']==f.stem and rec['decision'] in ('ACCEPT','REJECT') and rec['qualification']=='NOT_EVALUATED' and (rec['decision']=='REJECT' or rec['freshness_at_review']=='MATCHED_LOCAL_INPUTS'),'REVIEW_INVALID')
            state=freshness(root,r,p,items,git_reader=git_reader) if recheck and rec and rec['decision']=='ACCEPT' else 'NOT_CHECKED_NOW'
            for result in r['results']:
                rows[r['repo'],result['request_id']]['returns'].append({'sha256':f.stem,'verdict':result['verdict'],'review':rec['decision'] if rec else 'PENDING','freshness':state})
        except (OSError,ValueError,KeyError,TypeError,ImportError) as e:invalid.append({'return_sha256':f.stem,'reason':str(e)[:200]})
    for row in rows.values():
        if row['repo'] not in registered:continue
        a=[x for x in row['returns'] if x['review']=='ACCEPT'];pending=any(x['review']=='PENDING' for x in row['returns'])
        if len(a)>1:row['status']='CONFLICT_REVIEW_REQUIRED'
        elif a and pending:row['status']='ADDITIONAL_RETURN_PENDING_REVIEW'
        elif a:row['status']='ACCEPTED_'+a[0]['verdict'] if a[0]['freshness']=='MATCHED_LOCAL_INPUTS' else 'RECHECK_REQUIRED' if not recheck else 'STALE_OR_UNVERIFIED'
        elif pending:row['status']='PENDING_REVIEW'
        elif row['returns']:row['status']='REJECTED'
    return {'format':'koa.owner-evidence-matrix.v1','classification':'PRIVATE','qualification':'NOT_EVALUATED','campaign_sha256':campaign_hash,'as_of':datetime.now(timezone.utc).isoformat(),'rechecked':recheck,'rows':list(rows.values()),'invalid_returns':invalid}


def template(root,campaign_hash,repo):
    ph,p=get_campaign(root,campaign_hash)[repo]
    return {'format':'koa.owner-evidence-template.v1','instructions':'Private draft only. Complete response using native evidence; sign exact response.json bytes with the independently enrolled owner key. Do not return this template as evidence.','response':{'format':FORMAT,'campaign_sha256':campaign_hash,'packet_sha256':ph,'repo':repo,'key_fingerprint':None,'revision':p['task']['revision_context'],'created_at':None,'environment_sha256':None,'results':[],'artifacts':{}},'requests':request_items(p)}


def list_hashes(root,category,suffix):
    c.require(category in ('campaigns','returns'),'CATEGORY');p=_plain(folder(root)/category)
    return sorted(f.stem for f in p.glob('*'+suffix) if c.hexhash(f.stem)) if p.is_dir() else []
