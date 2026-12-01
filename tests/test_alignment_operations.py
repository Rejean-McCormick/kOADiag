import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from koa_ecosystem_diag.alignment_operations import DEFAULT, load_settings, save_settings, dashboard, assess_watch, audit_import, AUDIT_IMPORT_SHA256
from koa_ecosystem_diag.alignment_analysis import digest
from koa_ecosystem_diag.alignment_qualification import private_base
import test_alignment_qualification as fixtures

class SettingsTest(unittest.TestCase):
    def test_scope_and_persistence(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'LOCALAPPDATA':t}):
            root=Path(t).parent/'checkout-one'; other=root.with_name('checkout-two')
            self.assertEqual(load_settings(root),DEFAULT)
            save_settings(root,{**DEFAULT,'startup':True,'interval_minutes':15})
            self.assertTrue(load_settings(root)['startup']); self.assertEqual(load_settings(root)['interval_minutes'],15)
            self.assertEqual(load_settings(other),DEFAULT)
    def test_bad_settings(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'LOCALAPPDATA':t}):
            root=Path(t).parent/'checkout-one'
            for value in (True,-1,1,2,100):
                with self.assertRaises(ValueError): save_settings(root,{**DEFAULT,'interval_minutes':value})
            p=private_base(root); p.mkdir(parents=True); (p/'operations.json').write_text('{"startup":true}')
            with self.assertRaises(ValueError): load_settings(root)
    def test_inside_checkout(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'LOCALAPPDATA':t}):
            with self.assertRaises(ValueError): save_settings(t,DEFAULT)

class OperationsTest(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.QualificationTest('test_missing_and_review_required'); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name}); self.env.start(); self.addCleanup(self.env.stop)
    def test_dashboard_separate_axes(self):
        f=self.f; before=deepcopy((f.result,f.analysis)); d=dashboard(f.result,f.analysis)
        self.assertEqual(sum(d['statuses'].values()),d['repositories']); self.assertEqual(d['qualification'],'NOT_EVALUATED'); self.assertNotIn('ALIGNED',d['statuses']); self.assertEqual(before,(f.result,f.analysis))
    def test_proof_watch_and_change(self):
        f=self.f; f.receipt(); path=f.directory/'policy.json'; path.write_text(json.dumps(f.policy),encoding='utf8')
        watch={'policy':str(path),'directory':str(f.directory),'accepted_sha256':digest(f.policy)}
        a,p=assess_watch(f.f.root,f.result,f.analysis,watch); self.assertEqual(a['results'][0]['state'],'CURRENT_PASS'); self.assertTrue(p.is_file()); self.assertEqual(a['qualification'],'NOT_EVALUATED')
        f.policy['requirements'][0]['receipt_sha256']=None; path.write_text(json.dumps(f.policy),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'POLICY_REVIEW_REQUIRED'): assess_watch(f.f.root,f.result,f.analysis,watch)
    def test_audit_reject_wrong_importer(self):
        f=self.f; root=Path(self.tmp.name)/'audit'; script=root/'koa_audit/alignment_import.py'; script.parent.mkdir(parents=True); script.write_text('raise RuntimeError()')
        with self.assertRaisesRegex(ValueError,'AUDIT_IMPORTER_NOT_APPROVED'): audit_import(f.f.root,f.result,f.analysis,root)
        self.assertFalse(list(Path(self.tmp.name).rglob('audit-candidates/*.json')))
    def test_audit_fixed_launcher(self):
        # Mock only the importer process and its hash; actual roundtrip is separate.
        f=self.f; root=Path(self.tmp.name)/'audit'; script=root/'koa_audit/alignment_import.py'; script.parent.mkdir(parents=True); script.write_text('# fixture')
        from koa_ecosystem_diag.alignment_analysis import sha
        from subprocess import CompletedProcess
        response={'state':'IMPORTED_CANDIDATE','run_id':f.result[0]['run_id']}
        with patch('koa_ecosystem_diag.alignment_operations.AUDIT_IMPORT_SHA256',sha(script.read_bytes())),patch('koa_ecosystem_diag.alignment_operations.subprocess.run',return_value=CompletedProcess([],0,json.dumps(response).encode(),b'')) as run:
            self.assertEqual(audit_import(f.f.root,f.result,f.analysis,root),response)
            args,kw=run.call_args; self.assertEqual(args[0][1:3],['-I','-c']); self.assertEqual(kw['timeout'],30); self.assertTrue(kw['capture_output'])
            if os.name=='nt': self.assertTrue(kw['creationflags'])
            data=json.loads(Path(args[0][-1]).read_text(encoding='utf8')); self.assertEqual(data['classification'],'PRIVATE'); self.assertNotIn('demo/',json.dumps(data))

class NativeSelectionTest(unittest.TestCase):
    def test_exact_allowlist_and_dedup(self):
        from koa_ecosystem_diag.alignment_operations import native_selection
        from pathlib import PurePosixPath
        row={'id':'native-fixture','owner':'Owner','kind':'unittest','modes':['developpement']}
        reg={'entries':[row],'roots':{'Owner':'dir/repo'}}
        req={'test_id':'native-fixture','owner':'demo/a','edge_id':'one','action':'OWNER_REVALIDATION_REQUIRED','reason':'MISSING'}
        with tempfile.TemporaryDirectory() as t, patch('koa_ecosystem_diag.version_inventory._registry',return_value=([('demo/a','C0',PurePosixPath('dir/repo')),('demo/b','C0',PurePosixPath('dir/other'))],[])),patch('koa_ecosystem_diag.native_validations.registry',return_value=reg),patch('koa_ecosystem_diag.native_validations.describe',return_value='python -m unittest discover'):
            sel=native_selection(t,{'revalidation_plan':[req,{**req,'edge_id':'two'},{**req,'owner':'demo/b'},{**req,'action':'RESOLVE_INPUT_OR_OWNER_REVIEW_FIRST'}]})
            self.assertEqual(len(sel['tests']),1); self.assertEqual(sel['tests'][0]['edges'],['one','two']); self.assertEqual(len(sel['deferred']),2)
            row['kind']='script'; self.assertFalse(native_selection(t,{'revalidation_plan':[req]})['tests'])
    def test_review_digest_refuses_execution(self):
        from koa_ecosystem_diag.alignment_operations import execute_native_selection
        from threading import Event
        with patch('koa_ecosystem_diag.alignment_operations.assess_watch',return_value=({},None)),patch('koa_ecosystem_diag.alignment_operations.native_selection',return_value={'tests':[{}]}),patch('koa_ecosystem_diag.ecosystem_campaign._execute_worker') as execute:
            with self.assertRaisesRegex(ValueError,'NATIVE_SELECTION_REVIEW_REQUIRED'):
                execute_native_selection('.',None,None,None,'0'*64,cancel=Event(),notify=lambda *_:None)
            execute.assert_not_called()

if __name__=='__main__': unittest.main()
