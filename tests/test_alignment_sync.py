import json, os, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from koa_ecosystem_diag import alignment_sync as sync
from koa_ecosystem_diag.alignment_history import archive
from koa_ecosystem_diag.alignment_qualification import private_base
import test_alignment_analysis as fixtures

class SyncTest(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.AnalysisTest(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.f.repo('a'); self.f.repo('b',deps={'a':'1.0.0'}); i,d,a=self.f.scan(); self.result=(i,d); self.analysis=a; self.root=self.f.root
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.env=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name}); self.env.start(); self.addCleanup(self.env.stop)
        self.audit=Path(self.tmp.name)/'audit'; self.script=self.audit/'koa_audit'/'alignment_observatory.py'; self.script.parent.mkdir(parents=True); self.script.write_text('# test')
    def enable(self):
        with patch.object(sync,'IMPORT_SHA',sync.sha(self.script.read_bytes())): sync.configure(self.root,self.audit)
    def test_projection_minimal(self):
        before=deepcopy((self.result,self.analysis)); d=sync.projection(self.root,self.result,self.analysis); self.assertEqual(before,(self.result,self.analysis)); self.assertEqual(d['qualification'],'NOT_EVALUATED'); self.assertEqual(len(d['repositories']),2); self.assertEqual(d['edges'][0]['consumer'],'demo/b'); self.assertNotIn(str(self.root),json.dumps(d)); self.assertNotIn('locator',json.dumps(d)); self.assertEqual(d['repositories'][0]['versions'],['1.0.0']); self.assertNotIn('ALIGNED',[r['status'] for r in d['repositories']])
    def test_disabled_and_wrong_importer(self):
        self.assertTrue(sync.sync(self.root)['disabled']); self.assertFalse(sync.settings(self.root)['enabled'])
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'): sync.configure(self.root,self.audit)
        self.assertFalse(sync.settings(self.root)['enabled'])
    def test_scope_persistence(self):
        self.enable(); self.assertTrue(sync.settings(self.root)['enabled']); self.assertFalse(sync.settings(self.root/'other')['enabled']); sync.configure(self.root); self.assertTrue(sync.sync(self.root)['disabled'])
    def test_retry_and_ack(self):
        self.enable(); run=archive(private_base(self.root),self.result,self.analysis); proj=sync.projection(self.root,self.result,self.analysis); h=sync.sha(sync.canonical(proj)); record=Path(self.tmp.name)/'kOA-GitHub-Audit'/'alignment-observatory'/'records'/sync.scope_id(self.root)/(run.name+'.json')
        def send(*_):
            record.parent.mkdir(parents=True,exist_ok=True); record.write_text(json.dumps({'sha256':h,'data':proj})); return {'run_id':run.name,'sha256':h,'state':'IMPORTED'}
        with patch.object(sync,'IMPORT_SHA',sync.sha(self.script.read_bytes())),patch.object(sync,'send',side_effect=ValueError('FAIL')):
            self.assertEqual(sync.sync(self.root)['pending'],1)
        with patch.object(sync,'IMPORT_SHA',sync.sha(self.script.read_bytes())),patch.object(sync,'send',side_effect=send) as m:
            self.assertEqual(sync.sync(self.root)['sent'],1); self.assertEqual(sync.sync(self.root)['pending'],0); self.assertEqual(m.call_count,1); record.unlink(); self.assertEqual(sync.sync(self.root)['sent'],1)
    def test_send_ack_validation(self):
        data=sync.projection(self.root,self.result,self.analysis)
        with patch.object(sync,'IMPORT_SHA',sync.sha(self.script.read_bytes())),patch.object(sync.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'{"state":"IMPORTED"}',b'')) as call:
            with self.assertRaisesRegex(ValueError,'ACK_INVALID'): sync.send(self.root,self.audit,data)
            self.assertEqual(call.call_args.args[0][1:3],['-I','-c']); self.assertTrue(call.call_args.kwargs['capture_output']); self.assertFalse(list(private_base(self.root).glob('.a9-transfer-*')))
    def test_legacy_skipped(self):
        from koa_ecosystem_diag.alignment_cli import save
        self.enable(); save(*self.result,private_base(self.root))
        with patch.object(sync,'IMPORT_SHA',sync.sha(self.script.read_bytes())),patch.object(sync,'send') as m:
            d=sync.sync(self.root); self.assertEqual(d['pending'],0); self.assertEqual(d['legacy_skipped'],1); m.assert_not_called()
