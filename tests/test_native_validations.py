from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
from koa_ecosystem_diag import native_validations as native, ecosystem_campaign as campaign

class NativeValidationTests(TestCase):
    def test_profiles_no_release_or_e2e(self):
        tool=Path(__file__).resolve().parents[1]
        dev=campaign.plan(tool,'developpement'); doc=campaign.plan(tool,'documentaire')
        self.assertNotIn('native-compendium-pending', {s.id for s in dev+doc})
        self.assertFalse(any(s.owner == 'Compendium' for s in dev+doc))
        self.assertIn('native-doc-sources', {s.id for s in doc})
        self.assertTrue(all(s.id.startswith('native-') and not s.after for s in dev))
        self.assertFalse(any(s.id=='native-doc-integrity' for s in dev+doc))
        self.assertFalse(any(s.id.startswith('native-') for s in campaign.plan(tool,'rapide')))
        self.assertNotIn('sha256',json.dumps(native.registry()))

    def test_registry_invalid_format(self):
        with TemporaryDirectory() as temp:
            file=Path(temp)/'registry.json';file.write_text('{}')
            with patch.object(native,'REGISTRY',file),self.assertRaises(ValueError):native.registry()

    def test_current_script_runs_after_edit_no_pins(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); folder=root/'reports';folder.mkdir(); base=root/'C0';base.mkdir()
            script=base/'test.py';script.write_text('print("PASS: old")\n',encoding='utf-8')
            row=dict(id='native-fixture',owner='C0',required='test.py',kind='script',args=['test.py'],marker='PASS:',modes=['developpement'])
            reg={'roots':{'C0':'C0'},'entries':[row]}
            with patch.object(native,'registry',return_value=reg):
                self.assertEqual(native.run(root,folder,row['id'],'developpement',lambda _:None)['verdict'],'PASS')
                script.write_text('print("PASS: changed")\n',encoding='utf-8')
                result=native.run(root,folder,row['id'],'developpement',lambda _:None)
            self.assertEqual(result['verdict'],'PASS'); self.assertIn('changed',Path(result['local_log']).read_text())

    def test_missing_script_and_pending_do_not_execute(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); folder=root/'reports';folder.mkdir()
            with patch.object(native.subprocess,'Popen') as popen:
                self.assertEqual(native.run(root,folder,'native-gf-albanian','developpement',lambda _:None)['verdict'],'BLOCKED')
                self.assertEqual(native.run(root,folder,'native-gf-real-pending','developpement',lambda _:None)['verdict'],'BLOCKED')
                popen.assert_not_called()

    def test_unittest_dynamic_counts(self):
        row=native.lookup('native-doc-tests')
        for n in (1,92,137):
            out={'counts':{'tests':n},'ok':True,'failed':False}
            self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')
        out={'counts':{'tests':9,'skipped':9},'ok':True,'failed':False}
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PARTIAL')
        self.assertEqual(native._interpret(row,1,out)['verdict'],'FAIL')

    def test_pytest_output(self):
        row=native.lookup('native-gf-wordbench');out={'counts':{}}
        native._parse(row,'=== 81 passed, 2 skipped, 1 warning in 3.04s ===',out)
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')
        self.assertEqual(native._interpret(row,5,out)['verdict'],'PARTIAL')
        self.assertEqual(native._interpret(row,1,out)['verdict'],'FAIL')

    def test_no_fixed_source_counts(self):
        row=native.lookup('native-doc-sources')
        for n in (87,95):
            observed=dict(catalog_sources=n,catalog_reported_sources=n,language_count=19,language_domains_present=True,missing_sources=[],missing_languages=[])
            out={'counts':{},'sources':observed}
            self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')
            observed['missing_sources']=['Missing']
            self.assertEqual(native._interpret(row,0,out)['verdict'],'WARN')

    def test_worker_dispatch_and_wrong_profile(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.object(native,'run',return_value={'verdict':'PASS'}) as run:
                campaign._worker(root,root,root,'native-doc-sources','developpement','',False,lambda _:None)
                run.assert_called_once()
            self.assertEqual(native.run(root,root,'native-doc-sources','rapide',lambda _:None)['verdict'],'BLOCKED')

    def test_symlink_escape_denied(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            with self.assertRaises(ValueError):native._safe(root,'../outside')

    def test_diagnostic_log_reports_non_pass(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/'native-a.log').write_text('trace: failure',encoding='utf-8')
            summary={'mode':'developpement','verdict':'FAIL','started_at_utc':'start','ended_at_utc':'end','plan':[{'id':'native-a','owner':'Owner','label':'check'}],'results':{'native-a':{'verdict':'FAIL','detail':'error'}}}
            text=native.write_diagnostic_log(folder,summary).read_text(encoding='utf-8')
            self.assertIn('[FAIL] native-a',text); self.assertIn('trace: failure',text)

    def test_src_layouts_and_collection_errors(self):
        for key,pkg in [('native-gf-wordbench','gf_wordbench'),('native-dik','dik')]:
            row=native.lookup(key)
            self.assertEqual(row['src_path'],'src')
            out={'counts':{'errors':5}}
            native._parse(row,f"E ModuleNotFoundError: No module named '{pkg}'",out)
            self.assertEqual(native._interpret(row,2,out)['verdict'],'BLOCKED')
            out['counts']['failed']=1
            self.assertEqual(native._interpret(row,2,out)['verdict'],'FAIL')
        self.assertEqual(native.lookup('native-semantik-phrase')['src_path'],'src')

    def test_unittest_failure_counts(self):
        row=native.lookup('native-doc-tests')
        out={'counts':{}}
        native._parse(row,'Ran 232 tests in 17.968s',out)
        native._parse(row,'FAILED (errors=3, skipped=2)',out)
        self.assertEqual(out['counts'],{'tests':232,'errors':3,'skipped':2,'passed':227})
        self.assertEqual(native._interpret(row,1,out)['verdict'],'FAIL')

    def test_local_src_used_without_install(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); folder=root/'reports';folder.mkdir()
            base=root/'owner'; (base/'src'/'fixture_pkg').mkdir(parents=True)
            (base/'src'/'fixture_pkg'/'__init__.py').write_text('VALUE=7',encoding='utf-8')
            (base/'tests').mkdir()
            (base/'tests'/'test_a.py').write_text(
                'import unittest, fixture_pkg\\nclass T(unittest.TestCase):\\n def test_value(self): self.assertEqual(fixture_pkg.VALUE,7)\\n'.replace('\\n','\n'),encoding='utf-8')
            row=dict(id='native-fixture',owner='Owner',required='tests',kind='unittest',args=['-m','unittest','discover','-s','tests','-v'],modes=['developpement'],src_path='src')
            with patch.object(native,'registry',return_value={'roots':{'Owner':'owner'},'entries':[row]}):
                result=native.run(root,folder,row['id'],'developpement',lambda _:None)
            self.assertEqual(result['verdict'],'PASS')
            self.assertTrue(json.loads(Path(result['report']['path']).read_text(encoding='utf-8'))['python_executable'])

    def test_real_gf_requires_opt_in_and_no_skips(self):
        row=native.lookup('native-gf-real-pending')
        self.assertTrue(row['requires_gf'])
        with TemporaryDirectory() as temp, patch.dict(native.os.environ, {'KOA_DIAG_REAL_GF':'0'}), patch.object(native.subprocess,'Popen') as popen:
            root=Path(temp)
            self.assertEqual(native.run(root,root,row['id'],'developpement',lambda _:None)['verdict'],'BLOCKED')
            popen.assert_not_called()
        self.assertEqual(native._interpret(row,0,{'counts':{'passed':5,'skipped':1}})['verdict'],'PARTIAL')
        self.assertEqual(native._interpret(row,0,{'counts':{'passed':5}})['verdict'],'PASS')

    def test_spek_uses_owner_pytest_and_wordbench_budget(self):
        self.assertEqual(native.lookup('native-spek')['kind'],'pytest')
        self.assertIn('tests',native.lookup('native-spek')['args'])
        self.assertEqual(native.lookup('native-gf-wordbench')['modes'],['developpement'])
        self.assertLessEqual(native.lookup('native-gf-wordbench')['timeout'],300)
        full=native.lookup('native-gf-wordbench-exhaustive')
        self.assertEqual(full['modes'],['approfondie'])
        self.assertIn('tests/components',full['args'])
        self.assertIn('tests/unit',full['args'])
        self.assertIn('addopts=',native.lookup('native-runtime-orchestrator')['args'])
        self.assertIn('--maxfail=10',native.lookup('native-gf-wordbench')['args'])

    def test_konstellation_fixed_node_commands_and_profiles(self):
        rows=[r for r in native.registry()['entries'] if r['kind']=='node']
        self.assertEqual(len(rows),6)
        for row in rows:
            self.assertEqual(row['args'],native.NODE_COMMANDS[row['id']])
            self.assertNotIn('documentaire',row['modes'])
        with TemporaryDirectory() as temp:
            data=native.registry(); next(r for r in data['entries'] if r['kind']=='node')['args']=['-e','evil()']
            file=Path(temp)/'registry.json';file.write_text(json.dumps(data))
            with patch.object(native,'REGISTRY',file),self.assertRaises(ValueError):native.registry()

    def test_node_tap_json_and_build_results(self):
        row=native.lookup('native-konstellation-koreograph');out={'counts':{}}
        for line in ('# tests 32','# pass 32','# fail 0','# cancelled 0','# skipped 0','# todo 0'):native._parse(row,line,out)
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')
        out['counts'].update(tests=33,skipped=1)
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PARTIAL')
        self.assertEqual(native._interpret(row,0,{'counts':{}})['verdict'],'PARTIAL')
        self.assertEqual(native._interpret(row,1,out)['verdict'],'FAIL')
        row=native.lookup('native-konstellation-security');out={'counts':{}}
        native._parse(row,'{"files": 50, "problems": []}',out)
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')
        out['node_json']=['{"problems": ["error"]}']
        self.assertEqual(native._interpret(row,0,out)['verdict'],'FAIL')
        row=native.lookup('native-konstellation-build');out={'counts':{}}
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PARTIAL')
        native._parse(row,'[build] Complete!',out)
        self.assertEqual(native._interpret(row,0,out)['verdict'],'PASS')

    def test_node_missing_or_old_blocks_without_execution(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);base=root/'Konstellation/Konstellation';(base/'tests').mkdir(parents=True)
            (base/'tests/koreograph.test.mjs').write_text('fixture')
            with patch.object(native.shutil,'which',return_value=None),patch.object(native.subprocess,'Popen') as popen:
                self.assertEqual(native.run(root,root,'native-konstellation-koreograph','developpement',lambda _:None)['verdict'],'BLOCKED');popen.assert_not_called()
            with patch.object(native.shutil,'which',return_value='node'),patch.object(native.subprocess,'run',return_value=native.subprocess.CompletedProcess([],0,'v22.16.0\n','')),patch.object(native.subprocess,'Popen') as popen:
                self.assertEqual(native.run(root,root,'native-konstellation-koreograph','developpement',lambda _:None)['verdict'],'BLOCKED');popen.assert_not_called()
