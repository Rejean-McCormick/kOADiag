from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock
from unittest.mock import Mock, patch
import json
import time
import unittest

from koa_ecosystem_diag import ecosystem_campaign as campaign, ik_e2e


class CampaignTests(unittest.TestCase):
    def test_scope_excludes_browser_and_maps_required_journey(self):
        with TemporaryDirectory() as directory:
            tool = Path(directory)
            required = [{'boundary_key': 'a' * 20, 'required': True, 'source_repo': 'Orgo',
                         'target_repo': 'Konnaxion', 'contract': 'accountability.impact.publish/1.0.0'},
                        {'boundary_key': 'b' * 20, 'required': True, 'source_repo': 'Daat',
                         'target_repo': 'Kristal-Framework', 'contract': ''}]
            with patch.object(campaign.boundary_registry, 'read', return_value={'relations': required}):
                plans = {mode: campaign.plan(tool, mode) for mode in campaign.BUDGETS}
            self.assertEqual([item.id for item in plans['rapide']], ['transversal', 'ik-preflight'])
            self.assertEqual(sum(item.id == 'koali' for item in plans['approfondie']), 1)
            journey = next(item for item in plans['approfondie'] if item.id == 'ik-e2e')
            self.assertEqual(journey.boundaries, ('a' * 20,))
            self.assertTrue(next(item for item in plans['approfondie'] if item.id == 'boundary-' + 'b' * 20).blocked)
            self.assertNotIn('medikristal', str(plans).lower())
            self.assertNotIn('playwright', str(plans).lower())

    def test_owner_selections_match_verified_command_surfaces(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for _, folder, target, program in campaign.OWNERS.values():
                (root / target).mkdir(parents=True, exist_ok=True)
                (root / folder).mkdir(parents=True, exist_ok=True)
                (root / folder / program).touch()
            expected = {'orgo': ['database'], 'konnaxion': ['backend'],
                        'koali': ['koali-final'], 'semantik': ['standard'],
                        'kristal': ['conform', 'V10-Standard']}
            for key, fragments in expected.items():
                args, directory, _ = campaign._selection(root, root, key, 'approfondie')
                for fragment in fragments:
                    self.assertIn(fragment, args)
                self.assertTrue(directory.is_dir())
            args, _, _ = campaign._selection(root, root, 'kristal', 'intermediaire')
            self.assertEqual(args[2:4], ['run-level', 'K32'])

    def test_owner_campaign_drift_does_not_silently_enable_browser(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder / 'kdiag_manifest.json'
            closure = campaign.REVIEWED_LEVELS['backend'].split()
            manifest = {'campaigns': {'backend': {'levels': closure}},
                        'levels': [{'id': level, 'depends_on': []} for level in closure]}
            path.write_text(json.dumps(manifest), encoding='utf-8')
            command = ['python', 'kdiag.py', 'run', 'backend']
            self.assertTrue(campaign._reviewed_command('konnaxion', command, folder))
            manifest['levels'][0]['depends_on'].append('N05')
            manifest['levels'].append({'id': 'N05'})
            path.write_text(json.dumps(manifest), encoding='utf-8')
            self.assertFalse(campaign._reviewed_command('konnaxion', command, folder))

    def test_konnaxion_uses_working_unittest_discovery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            backend = root / 'Konnaxion/Konnaxion/backend'
            exe = backend / '.venv' / ('Scripts/python.exe' if campaign.os.name == 'nt' else 'bin/python')
            exe.parent.mkdir(parents=True)
            exe.touch()
            command, cwd, _ = campaign._selection(root, root, 'kx-contracts', 'intermediaire')
            self.assertEqual(cwd, backend)
            self.assertEqual(command[1:], ['-m', 'unittest', 'discover', '-s', 'konnaxion/ethikos/tests',
                                           '-p', 'test_interaction_kernel_contract.py', '-v'])

    def test_diagnostic_errors_do_not_copy_credentials(self):
        raw = 'LevelUpDiag error: Target repository root is not a directory: postgresql://user:secret@host'
        detail = campaign._failure_signal(raw)
        self.assertIn('Répertoire cible', detail)
        self.assertNotIn('secret', detail)
        self.assertEqual(campaign._failure_signal("ModuleNotFoundError: No module named 'testlib'"),
                         'ModuleNotFoundError · module testlib')

    def test_scheduler_parallelism_dependency_and_resource_exclusion(self):
        steps = (campaign.Step('a', 'Orgo', 'first', 3, ('db',)),
                 campaign.Step('b', 'Orgo', 'second', 3, ('db',)),
                 campaign.Step('c', 'Koali', 'independent', 3),
                 campaign.Step('d', 'Orgo', 'dependent', 3, (), ('b',)))
        a_started, c_started = Event(), Event()
        lock = Lock()
        active = set()
        finished = set()

        def execute(python, tool, root, folder, step, mode, world, approved, timeout, cancel, notify):
            try:
                with lock:
                    if step.id == 'b':
                        self.assertNotIn('a', active)
                    if step.id == 'd':
                        self.assertIn('b', finished)
                    active.add(step.id)
                if step.id == 'a':
                    a_started.set()
                    self.assertTrue(c_started.wait(1))
                elif step.id == 'c':
                    c_started.set()
                    self.assertTrue(a_started.wait(1))
                else:
                    time.sleep(0.01)
                return campaign._result('PASS')
            finally:
                with lock:
                    active.discard(step.id)
                    finished.add(step.id)

        with TemporaryDirectory() as directory, patch.object(campaign, 'plan', return_value=steps):
            folder = Path(directory)
            summary, path = campaign.run(folder, folder, 'intermediaire', execute=execute)
            self.assertEqual(summary['verdict'], 'PASS')
            self.assertEqual(json.loads(path.read_text())['verdict'], 'PASS')

    def test_budget_leaves_future_control_incomplete(self):
        steps = (campaign.Step('a', 'Orgo', 'first', 5),
                 campaign.Step('b', 'Orgo', 'second', 5, after=('a',)))
        # Advance only the scheduler's clock, not the system clock. Real I/O
        # and thread startup latency must not consume this synthetic budget.
        clock = Mock(wraps=time)
        clock.monotonic.return_value = 100.0

        def execute(*args):
            self.assertEqual(args[4].id, 'a')
            clock.monotonic.return_value = 102.0
            return campaign._result('PASS')

        with (TemporaryDirectory() as directory,
              patch.object(campaign, 'plan', return_value=steps),
              patch.object(campaign, 'time', clock)):
            folder = Path(directory)
            summary, _ = campaign.run(folder, folder, 'intermediaire', execute=execute, budget=1.0)
            self.assertEqual(summary['results']['a']['verdict'], 'PASS')
            self.assertEqual(summary['results']['b']['verdict'], 'TIMEOUT')
            self.assertEqual(summary['verdict'], 'PARTIAL')

    def test_cancellation_persists_already_completed_results(self):
        cancel = Event()
        steps = (campaign.Step('a', 'Orgo', 'first', 5),
                 campaign.Step('b', 'Orgo', 'second', 5, after=('a',)))

        def notify(kind, key, data):
            if (kind, key) == ('done', 'a'):
                cancel.set()

        with TemporaryDirectory() as directory, patch.object(campaign, 'plan', return_value=steps):
            folder = Path(directory)
            _, path = campaign.run(folder, folder, 'intermediaire', cancel=cancel, notify=notify,
                                   execute=lambda *args: campaign._result('PASS'))
            results = json.loads(path.read_text())['results']
            self.assertEqual([results[x]['verdict'] for x in ('a', 'b')], ['PASS', 'CANCELLED'])

    def test_transaction_never_runs_without_authorization(self):
        task = Mock()
        with patch.object(ik_e2e, 'run_e2e', task):
            result = campaign._worker(Path('.'), Path('.'), Path('.'), 'ik-e2e', 'approfondie',
                                      '', False, lambda _: None)
        self.assertEqual(result['verdict'], 'BLOCKED')
        task.assert_not_called()

    def test_execution_lock_refuses_duplicate_campaign(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            with campaign._execution_lock(folder), self.assertRaises(RuntimeError):
                with campaign._execution_lock(folder):
                    pass
            with campaign._execution_lock(folder):
                self.assertTrue((folder / campaign.REPORTS / 'execution.lock').is_file())


if __name__ == '__main__':
    unittest.main()
