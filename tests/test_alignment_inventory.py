"""Synthetic local repositories: no remote access or owner tests."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from koa_ecosystem_diag.version_inventory import observe, Cancelled
from koa_ecosystem_diag.alignment_cli import validate, save, cli


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve(); self.reg = self.root / 'registry'; self.reg.mkdir()
        self.repo = self.root / 'sample'; self.repo.mkdir()
        self.write_registry()

    def write_registry(self):
        (self.reg/'repositories.json').write_text(json.dumps([{'github_repo':'demo/sample','local_root':r'C:\mycode\sample'}]),encoding='utf-8')
        (self.reg/'companion-tools.v1.json').write_text(json.dumps({'format':'koa.ecosystem.companion-tools.v1','repositories':[{'github_repo':'demo/tool','local_root':r'C:\mycode\missing'}]}),encoding='utf-8')

    def scan(self):
        result = observe(self.root,registry=self.reg); validate(result[0]); return result

    def git(self, *args, repo=None):
        return subprocess.check_output(['git','-C',str(repo or self.repo),*args],stderr=subprocess.DEVNULL,text=True).strip()

    def setup_git(self):
        if not shutil.which('git'): self.skipTest('Git unavailable')
        self.git('init','-b','main'); self.git('config','user.email','fixture@example.invalid'); self.git('config','user.name','Fixture')
        self.git('remote','add','origin','https://github.com/demo/sample.git')
        (self.repo/'package.json').write_text('{"name":"one","version":"1.2.3"}',encoding='utf-8')
        self.git('add','.'); self.git('commit','-m','fixture')

    def test_scope_missing_and_unknown_positions(self):
        inventory, details=self.scan(); self.assertEqual(details['registry_count'],2)
        self.assertEqual({x['scope'] for x in inventory['components']},{'C0','COMPANION'})
        missing=next(x for x in inventory['components'] if x['scope']=='COMPANION')
        self.assertEqual(missing['coverage'],'MISSING'); self.assertTrue(all(x is None for x in missing['positions'].values()))
        self.assertEqual(details['qualification'],'NOT_EVALUATED')

    def test_multi_package_and_digest(self):
        (self.repo/'package.json').write_text('{"name":"same","version":"1.2.3"}')
        sub=self.repo/'sub'; sub.mkdir(); (sub/'package.json').write_text('{"name":"same","version":"2.0.0"}')
        (sub/'pyproject.toml').write_text('[project]\nname="dynamic"\ndynamic=["version"]\n')
        inv,det=self.scan(); packages=det['repositories'][0]['packages']
        self.assertEqual({p['version'] for p in packages},{'1.2.3','2.0.0',None})
        self.assertEqual(len(inv['components']),5)
        for p in packages:
            path=self.repo/p['source']['locator'].split(':',1)[1]
            self.assertEqual(p['source']['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertIsNone(inv['components'][0]['positions']['local'])

    def test_git_dirty_tracking_and_detached(self):
        self.setup_git(); head=self.git('rev-parse','HEAD'); self.git('update-ref','refs/remotes/origin/main',head)
        self.git('config','branch.main.remote','origin'); self.git('config','branch.main.merge','refs/heads/main')
        inv,det=self.scan(); git=det['repositories'][0]['git']; self.assertEqual(git['revision'],head); self.assertEqual(git['dirty'],'CLEAN'); self.assertEqual(git['identity'],'MATCH'); self.assertEqual(git['tracking_relation'],'SAME'); self.assertIsNone(inv['components'][0]['positions']['remote'])
        (self.repo/'untracked.txt').write_text('local'); inv,det=self.scan(); self.assertEqual(det['repositories'][0]['git']['dirty'],'DIRTY')
        self.git('add','untracked.txt'); self.git('commit','-m','local'); inv,det=self.scan(); self.assertEqual(det['repositories'][0]['git']['tracking_relation'],'LOCAL_AHEAD')
        self.git('checkout','--detach'); self.git('pack-refs','--all'); inv,det=self.scan(); self.assertIsNone(det['repositories'][0]['git']['branch']); self.assertEqual(det['repositories'][0]['git']['revision'],self.git('rev-parse','HEAD'))

    def test_worktree(self):
        self.setup_git(); work=self.root/'work'; self.git('worktree','add','-b','work',str(work))
        (self.reg/'repositories.json').write_text(json.dumps([{'github_repo':'demo/sample','local_root':r'C:\mycode\work'}]))
        inv,det=self.scan(); self.assertEqual(det['repositories'][0]['git']['revision'],self.git('rev-parse','HEAD',repo=work)); self.assertEqual(det['repositories'][0]['git']['dirty'],'CLEAN')

    def test_refuse_symlink_and_bad_manifest(self):
        outside=self.root/'outside'; outside.mkdir(); (outside/'package.json').write_text('{"name":"x","version":"99"}')
        try: (self.repo/'linked').symlink_to(outside,target_is_directory=True)
        except OSError: self.skipTest('Symlink unavailable')
        (self.repo/'package.json').write_text('{broken'); (self.repo/'pyproject.toml').write_bytes(b'x'*600001)
        inv,det=self.scan(); self.assertEqual(det['repositories'][0]['packages'],[])
        self.assertEqual(sum(g['code']=='SOURCE_UNREADABLE_OR_UNSAFE' for g in det['repositories'][0]['gaps']),3)

    def test_duplicate_registry_rejected(self):
        p=self.reg/'repositories.json'; rows=json.loads(p.read_text()); p.write_text(json.dumps(rows+rows))
        with self.assertRaisesRegex(ValueError,'DUPLICATE'): self.scan()

    def test_cancel_no_export(self):
        with self.assertRaises(Cancelled): observe(self.root,registry=self.reg,stop=lambda:True)

    def test_progress_tracks_repositories_and_preserves_notify(self):
        progress, legacy = [], []
        inventory, details = observe(self.root, registry=self.reg,
            progress=lambda *args: progress.append(args), notify=lambda *args: legacy.append(args))
        self.assertEqual(progress, [(0,2,'demo/sample'), (1,2,'demo/tool'), (2,2,None)])
        self.assertEqual(legacy, [(0,2),(1,2),(2,2)])
        self.assertEqual(details['registry_count'], 2)
        validate(inventory)

    def test_cancel_during_progress_has_no_completion_event(self):
        events = []
        def report(*args): events.append(args)
        with self.assertRaises(Cancelled):
            observe(self.root, registry=self.reg, progress=report, stop=lambda: bool(events))
        self.assertEqual(events, [(0,2,'demo/sample')])

    def test_git_no_console_windows_and_portable_elsewhere(self):
        from koa_ecosystem_diag import version_inventory as mod
        with patch.object(mod.subprocess, 'run') as run:
            with patch.object(mod.sys, 'platform', 'win32'), patch.object(mod.subprocess, 'CREATE_NO_WINDOW', 0x08000000, create=True):
                mod._run_git(['git','status'], capture_output=True, timeout=6)
                run.assert_called_once_with(['git','status'], capture_output=True, timeout=6, creationflags=0x08000000)
            run.reset_mock()
            with patch.object(mod.sys, 'platform', 'linux'):
                mod._run_git(['git','status'], capture_output=True, timeout=6)
                run.assert_called_once_with(['git','status'], capture_output=True, timeout=6)

    def test_git_config_and_status_use_same_launcher(self):
        from koa_ecosystem_diag import version_inventory as mod
        self.setup_git()
        with patch.object(mod, '_run_git', wraps=mod._run_git) as runner:
            inv, details = self.scan()
        commands = [c.args[0] for c in runner.call_args_list]
        self.assertTrue(any(cmd[1]=='config' and '--file' in cmd for cmd in commands))
        self.assertTrue(any('status' in cmd and '--porcelain=v1' in cmd for cmd in commands))
        self.assertEqual(details['repositories'][0]['git']['dirty'], 'CLEAN')

    def test_export_hashes_and_no_overwrite(self):
        inv,det=self.scan(); out=self.root/'out'; run=save(inv,det,out)
        digests=json.loads((run/'SHA256SUMS.json').read_text())
        for name,digest in digests.items(): self.assertEqual(hashlib.sha256((run/name).read_bytes()).hexdigest(),digest)
        with self.assertRaises(FileExistsError): save(inv,det,out)
        self.assertEqual(len(list(out.iterdir())),1)

    def test_head_change_does_not_retain_revision(self):
        self.setup_git()
        from koa_ecosystem_diag import version_inventory as mod
        real=mod._git; count=0
        def changing(*args):
            nonlocal count
            result,gaps=real(*args);count+=1
            if count==2: result['revision']='f'*40
            return result,gaps
        with patch.object(mod,'_git',side_effect=changing): inv,det=self.scan()
        self.assertIsNone(inv['components'][0]['positions']['local']); self.assertIn('SCAN_CHANGED',[g['code'] for g in det['repositories'][0]['gaps']])

    def test_filter_config_refused(self):
        self.setup_git(); self.git('config','filter.bad.clean','echo unsafe')
        inv,det=self.scan(); self.assertEqual(det['repositories'][0]['git']['dirty'],'UNKNOWN')
        self.assertIn('GIT_METADATA_UNSAFE_OR_UNREADABLE',[g['code'] for g in det['repositories'][0]['gaps']])

    def test_cli_contract(self):
        import contextlib, io
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf): rc=cli(['observe','--root',str(self.root),'--registry',str(self.reg),'--json'])
        self.assertEqual(rc,10);validate(json.loads(buf.getvalue()))
