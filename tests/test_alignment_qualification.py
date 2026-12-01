"""A6/A7 tests use synthetic owner receipts, not owner certification."""
import contextlib, io, json, os, tempfile, unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
import test_alignment_analysis as fixtures
from koa_ecosystem_diag.alignment_analysis import digest, sha
from koa_ecosystem_diag.alignment_qualification import (proof_requests,evaluate,scoped_review,mandates,mandates_markdown,audit_projection,validate_audit,write_private,private_base)
from koa_ecosystem_diag.alignment_history import archive
from koa_ecosystem_diag.alignment_cli import cli

class QualificationTest(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.AnalysisTest('test_cancel'); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.p=self.f.repo('a'); self.c=self.f.repo('b',deps={'a':'1.0.0'}); self.f.init(self.p); self.f.init(self.c)
        _,_,a=self.f.scan(); self.eid=self.f.approve(a); self.scan(); self.directory=self.f.root/'evidence'; self.directory.mkdir()
        req=proof_requests(self.result,self.analysis)['requests'][0]; self.assertIsNotNone(req['context_sha256'])
        self.req=req
        self.policy={'format':'koa.alignment.proof-policy.v1','requirements':[{'edge_id':self.eid,'rule_sha256':req['rule_sha256'],'test_id':'owner-test','owner':'demo/b','test_sha256':'a'*64,'environment_sha256':'b'*64,'receipt_sha256':None}]}
    def scan(self):
        i,d,a=self.f.scan(); self.result=(i,d); self.analysis=a
    def receipt(self,verdict='PASS',**kw):
        payload=b'synthetic native output'; h=sha(payload); (self.directory/(h+'.artifact')).write_bytes(payload)
        r=self.policy['requirements'][0]; receipt={'format':'koa.alignment.native-receipt.v1',**{k:r[k] for k in ('edge_id','test_id','owner','test_sha256','environment_sha256')},'context_sha256':self.req['context_sha256'],'verdict':verdict,'completed_at':datetime.now(timezone.utc).isoformat(),'artifact_sha256':h}; receipt.update(kw)
        raw=json.dumps(receipt).encode(); rh=sha(raw); (self.directory/(rh+'.json')).write_bytes(raw); r['receipt_sha256']=rh
    def assess(self): return evaluate(self.result,self.analysis,self.policy,self.directory,accepted_policy_sha256=digest(self.policy))
    def test_missing_and_review_required(self):
        with self.assertRaisesRegex(ValueError,'POLICY_REVIEW'): evaluate(self.result,self.analysis,self.policy,self.directory,accepted_policy_sha256='0'*64)
        a=self.assess(); self.assertEqual(a['results'][0]['state'],'MISSING'); self.assertEqual(len(a['revalidation_plan']),1)
    def test_pass_and_explicit_review_no_global(self):
        self.receipt(); before=deepcopy((self.result,self.analysis)); a=self.assess(); self.assertEqual(a['results'][0]['state'],'CURRENT_PASS'); self.assertEqual(a['revalidation_plan'],[])
        with self.assertRaises(ValueError): scoped_review(a,[self.eid],accepted_assessment_sha256='0'*64)
        r=scoped_review(a,[self.eid],accepted_assessment_sha256=digest(a)); self.assertEqual(r['state'],'LOCALLY_REVIEWED_PASS'); self.assertEqual(r['qualification'],'NOT_EVALUATED'); self.assertEqual(before,(self.result,self.analysis))
    def test_failure_not_reviewable(self):
        self.receipt('FAIL'); a=self.assess(); self.assertEqual(a['results'][0]['state'],'CURRENT_FAIL')
        with self.assertRaises(ValueError): scoped_review(a,[self.eid],accepted_assessment_sha256=digest(a))
    def test_changed_clean_head_stale(self):
        self.receipt(); (self.p/'note.txt').write_text('change'); self.f.git(self.p,'add','.'); self.f.git(self.p,'commit','-m','change'); self.scan(); self.assertEqual(self.assess()['results'][0]['state'],'STALE')
    def test_unchanged_new_observation_reuses(self):
        self.receipt(); self.scan(); self.assertEqual(self.assess()['results'][0]['state'],'CURRENT_PASS')
    def test_dirty_unknown(self):
        self.receipt(); (self.p/'note.txt').write_text('change'); self.scan(); self.assertEqual(self.assess()['results'][0]['state'],'UNKNOWN')
    def test_environment_changed(self):
        self.receipt(); self.policy['requirements'][0]['environment_sha256']='c'*64; self.assertEqual(self.assess()['results'][0]['state'],'STALE')
    def test_tampered_artifact(self):
        self.receipt(); next(self.directory.glob('*.artifact')).write_bytes(b'tampered'); self.assertEqual(self.assess()['results'][0]['state'],'UNKNOWN')
    def test_tampered_receipt(self):
        self.receipt(); next(self.directory.glob('*.json')).write_text('{}'); self.assertEqual(self.assess()['results'][0]['state'],'UNKNOWN')
    def test_policy_owner_and_duplicate(self):
        self.policy['requirements'][0]['owner']='demo/c'
        with self.assertRaisesRegex(ValueError,'OWNER_NOT_ENDPOINT'): self.assess()
        self.policy['requirements'][0]['owner']='demo/b'; self.policy['requirements'].append(deepcopy(self.policy['requirements'][0]))
        with self.assertRaisesRegex(ValueError,'DUPLICATE'): self.assess()
    def test_mandates_and_markdown(self):
        m=mandates(self.result,self.analysis); self.assertEqual(m['mandates'][0]['repository'],'demo/b'); self.assertEqual(m['mandates'][0]['actions'][0]['edges'][0]['provider']['local']['version'],'1.0.0'); self.assertIn('PRIVATE',mandates_markdown(m,'en')); self.assertEqual(mandates_markdown({'x':'```'},'fr').count('```'),2)
    def test_audit_allowlist(self):
        p=validate_audit(audit_projection(self.result,self.analysis)); raw=json.dumps(p); self.assertNotIn('demo/',raw); self.assertNotIn('package.json',raw); self.assertNotIn(str(self.f.root),raw)
        p['counts']['secret']='no'
        with self.assertRaises(ValueError): validate_audit(p)
    def test_audit_reject_forged_green(self):
        p=audit_projection(self.result,self.analysis); p['counts']['statuses']['ALIGNED']=1; p['counts']['statuses']['REVALIDATE']=0
        with self.assertRaises(ValueError): validate_audit(p)
    def test_private_storage_and_cli(self):
        p=archive(self.f.root/'archive',self.result,self.analysis)
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'LOCALAPPDATA':t}):
            out=io.StringIO()
            with contextlib.redirect_stdout(out): self.assertEqual(cli(['mandates','--root',str(self.f.root),'--run',str(p),'--locale','en']),10)
            v=json.loads(out.getvalue()); file=Path(v['path']); self.assertTrue(file.is_file()); self.assertTrue(file.with_suffix('.md').is_file()); self.assertTrue(file.is_relative_to(Path(t)))
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.f.root)}):
            with self.assertRaisesRegex(ValueError,'INSIDE_CHECKOUTS'): private_base(self.f.root)
    def test_audit_check_cli(self):
        p=write_private(self.f.root/'out','audit-candidates',audit_projection(self.result,self.analysis)); out=io.StringIO()
        with contextlib.redirect_stdout(out): self.assertEqual(cli(['audit-check','--input',str(p)]),10)
        self.assertEqual(json.loads(out.getvalue())['classification'],'PRIVATE')

if __name__=='__main__': unittest.main()
