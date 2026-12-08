"""A17: signed claims, local trust, archive scope and explicit review."""
import io,json,zipfile,unittest
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from koa_ecosystem_diag import owner_evidence as e, contract_consolidation as a16, contract_discovery as d, contract_catalog as c
import test_alignment_contract_discovery as fixture

class OwnerEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.DiscoveryTests();self.f.setUp();self.addCleanup(self.f.doCleanups);self.root=self.f.root;self.repo=self.f.rid
        self.policy=self.f.f.reg/'contract-discovery-policy.v1.json';self.policy.write_bytes(a16.encoded({'format':'koa.contract-discovery-policy.v1','authorities':dict.fromkeys(['INTERNAL_INTERACTION','EXTERNAL_INTEGRATION','GOVERNANCE_REFERENCE'],self.repo),'logical_endpoints':[]}))
        self.testfile=self.f.new('tests/test_native.py',b'# native fixture\n');self.candidate=self.f.new();_,doc=d.collect(self.root);self.rev='a'*40
        for t in doc['native_evidence_requests']:t['inventory_revision_context']=self.rev
        plan=a16.build_plan(doc,(self.f.f.reg/'contract-registry.v1.json').read_bytes());self.camp=Path(self.f.f.tmp.name)/'campaign.zip';a16.write_campaign(plan,self.camp);self.ch=c.sha(self.camp.read_bytes());e.register_campaign(self.root,self.camp,self.ch)
        self.ph,self.packet=e.get_campaign(self.root,self.ch)[self.repo];self.items=e.request_items(self.packet);self.key=Ed25519PrivateKey.generate();self.pub=self.key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw);self.fp=c.sha(self.pub);e.enroll(self.root,self.repo,self.pub.hex(),self.fp)
        self.art=b'owner test log and evidence fixture';self.ah=c.sha(self.art);self.native=next(k for k,v in self.items.items() if v['kind']=='NATIVE_PROOF_REQUEST');self.body={'format':e.FORMAT,'campaign_sha256':self.ch,'packet_sha256':self.ph,'repo':self.repo,'key_fingerprint':self.fp,'revision':self.rev,'created_at':'2026-12-03T00:00:00Z','environment_sha256':self.ah,'results':[{'request_id':self.native,'verdict':'PASS','note':'Fixture only','artifact_sha256':self.ah,'tests':[{'id':p,'polarity':p,'verdict':'PASS','path':'tests/test_native.py','test_sha256':c.sha(self.testfile.read_bytes()),'log_sha256':self.ah} for p in ('POSITIVE','NEGATIVE')]}],'artifacts':{'artifacts/'+self.ah:self.ah}}
    def git(self,*args):return {'identity':'MATCH','dirty':'CLEAN','revision':self.rev},[]
    def pack(self,body=None,*,key=None,extra=None,tamper=False):
        raw=a16.encoded(self.body if body is None else body);sig=(key or self.key).sign(raw);b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            z.writestr('response.json',raw);z.writestr('signature.ed25519',sig);z.writestr('artifacts/'+self.ah,b'tampered' if tamper else self.art)
            for name,value in (extra or {}).items():z.writestr(name,value)
        return b.getvalue()
    def import_(self):
        p=Path(self.f.f.tmp.name)/'return.zip';p.write_bytes(self.pack());return e.import_response(self.root,p)[0].stem
    def test_signed_review_and_freshness(self):
        h=self.import_();self.assertEqual(self.import_(),h);row=lambda m:next(r for r in m['rows'] if r['repo']==self.repo and r['request_id']==self.native)
        self.assertEqual(row(e.matrix(self.root,self.ch))['status'],'PENDING_REVIEW');e.review(self.root,h,'ACCEPT','Reviewed fixture',git_reader=self.git)
        self.assertEqual(row(e.matrix(self.root,self.ch))['status'],'RECHECK_REQUIRED');m=e.matrix(self.root,self.ch,recheck=True,git_reader=self.git);self.assertEqual(row(m)['status'],'ACCEPTED_PASS');self.assertEqual(m['qualification'],'NOT_EVALUATED')
        self.testfile.write_bytes(b'changed');self.assertEqual(row(e.matrix(self.root,self.ch,recheck=True,git_reader=self.git))['status'],'STALE_OR_UNVERIFIED')
        with self.assertRaises(ValueError):e.review(self.root,h,'REJECT','change')
    def test_untrusted_tampered_and_traversal(self):
        for raw in (self.pack(key=Ed25519PrivateKey.generate()),self.pack(tamper=True),self.pack(extra={'../escape':b'x'}),self.pack(extra={'artifacts/evil':b'x'})):
            with self.assertRaises(ValueError):e.validate_response(self.root,raw)
        e.revoke(self.root,self.repo,self.fp)
        with self.assertRaisesRegex(ValueError,'KEY_NOT_TRUSTED'):e.validate_response(self.root,self.pack())
    def test_wrong_mandate_and_missing_negative(self):
        for field,value in [('packet_sha256','b'*64),('repo','demo/consumer')]:
            b=deepcopy(self.body);b[field]=value
            with self.assertRaises(ValueError):e.validate_response(self.root,self.pack(b))
        b=deepcopy(self.body);b['results'][0]['tests'].pop()
        with self.assertRaisesRegex(ValueError,'POSITIVE_NEGATIVE_REQUIRED'):e.validate_response(self.root,self.pack(b))
    def test_stale_dirty_and_baseline(self):
        h=self.import_();r,p,items=e.load_response(self.root,h)
        with self.assertRaisesRegex(ValueError,'CHECKOUT_UNVERIFIED'):e.review(self.root,h,'ACCEPT','dirty',git_reader=lambda *a:({'identity':'MATCH','dirty':'DIRTY','revision':self.rev},[]))
        self.policy.write_bytes(self.policy.read_bytes()+b' ')
        self.assertEqual(e.freshness(self.root,r,p,items,git_reader=self.git),'BASELINE_CHANGED');e.review(self.root,h,'REJECT','stale')
    def test_campaign_and_key_explicit_scope(self):
        with self.assertRaisesRegex(ValueError,'CAMPAIGN_APPROVAL_REQUIRED'):e.register_campaign(self.root,self.camp,'b'*64)
        with self.assertRaisesRegex(ValueError,'KEY_APPROVAL_REQUIRED'):e.enroll(self.root,self.repo,self.pub.hex(),'b'*64)
        self.assertEqual(e.template(self.root,self.ch,self.repo)['requests'],self.items)
        self.assertEqual(e.list_hashes(self.root/'other','campaigns','.zip'),[])
    def test_tk_manual(self):
        import tkinter as tk
        from types import SimpleNamespace
        from koa_ecosystem_diag.owner_evidence_ui import OwnerEvidencePage
        try:root=tk.Tk()
        except tk.TclError as exc:
            if 'display' in str(exc).lower():self.skipTest('Tk display unavailable')
            raise
        self.addCleanup(root.destroy);root.withdraw();a=SimpleNamespace(rootvar=tk.StringVar(root,value=str(self.root)))
        a.alignment_page=SimpleNamespace(busy=False,operations=SimpleNamespace(busy=False,sync_panel=SimpleNamespace(busy=False),other_busy=lambda:False))
        page=OwnerEvidencePage(root,a);page.pack();
        with patch.object(e,'freshness') as live:
            page.enter();page.campaign.set(self.ch);page.refresh();self.assertTrue(page.requests.get_children());live.assert_not_called();page.export();self.assertTrue(page.reports.path.is_file());a.rootvar.set(str(self.root/'other'));self.assertFalse(page.requests.get_children());self.assertIsNone(page.data)

    def test_conflicting_returns(self):
        h=self.import_();e.review(self.root,h,'ACCEPT','first',git_reader=self.git)
        body=deepcopy(self.body);body['results'][0]['note']='second independent claim';p=Path(self.f.f.tmp.name)/'second.zip';p.write_bytes(self.pack(body));h2=e.import_response(self.root,p)[0].stem;e.review(self.root,h2,'ACCEPT','second',git_reader=self.git)
        row=next(r for r in e.matrix(self.root,self.ch,recheck=True,git_reader=self.git)['rows'] if r['request_id']==self.native and r['repo']==self.repo);self.assertEqual(row['status'],'CONFLICT_REVIEW_REQUIRED')
    def test_revoked_accepted_return_is_not_accepted(self):
        h=self.import_();e.review(self.root,h,'ACCEPT','first',git_reader=self.git);e.revoke(self.root,self.repo,self.fp)
        m=e.matrix(self.root,self.ch,recheck=True,git_reader=self.git);self.assertEqual(len(m['invalid_returns']),1);self.assertNotIn('ACCEPTED_PASS',[r['status'] for r in m['rows']])

    def test_unregistered_historical_owner(self):
        h=self.import_();registry=self.f.f.reg/'repositories.json';rows=json.loads(registry.read_bytes());registry.write_text(json.dumps([r for r in rows if r['github_repo']!=self.repo]));
        self.assertIn(self.repo,e.get_campaign(self.root,self.ch));m=e.matrix(self.root,self.ch,recheck=True,git_reader=self.git);self.assertTrue(all(r['status']=='OWNER_NOT_REGISTERED' for r in m['rows'] if r['repo']==self.repo))
        with self.assertRaises(ValueError):e.enroll(self.root,self.repo,self.pub.hex(),self.fp)
        with self.assertRaisesRegex(ValueError,'OWNER_NOT_REGISTERED'):e.review(self.root,h,'ACCEPT','unknown owner',git_reader=self.git)
