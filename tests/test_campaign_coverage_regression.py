"""Local synthetic outputs only. No calls to repositories or services."""
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from koa_ecosystem_diag import ecosystem_campaign as campaign, validation_hub as hub


class CampaignCoverage(unittest.TestCase):
    def kx(self, text, code=0):
        root = Path.cwd()
        with patch.object(campaign, '_selection', return_value=(['fixture'], root, (root,))), \
                patch.object(subprocess, 'Popen') as launch:
            from io import BytesIO
            child = launch.return_value.__enter__.return_value
            child.stdout = BytesIO(text.encode())
            child.wait.return_value = code
            return campaign._run_owner(root, root, 'kx-contracts', 'intermediaire', lambda _: None)

    def test_unittest_must_confirm_a_real_success(self):
        cases = [
            ('Ran 0 tests in 0.0s\nOK', 0, 'PARTIAL'),
            ('Ran 1 test in 0.0s\nOK (skipped=1)', 0, 'PARTIAL'),
            ('Ran 2 tests in 0.0s\nOK (skipped=1, expected failures=1)', 0, 'PARTIAL'),
            ('Ran 1 test in 0.0s', 0, 'PARTIAL'),
            ('Ran 1 test in 0.0s\nFAILED (failures=1)', 1, 'FAIL'),
            ('command unavailable', 1, 'ERROR'),
            ('Ran 1 test in 0.0s\nOK', 0, 'PASS'),
        ]
        for out, code, expected in cases:
            with self.subTest(out=out):
                self.assertEqual(self.kx(out, code)['verdict'], expected)
        mixed = self.kx('Ran 3 tests in 0.0s\nOK (skipped=1, expected failures=1)')
        self.assertEqual(mixed['counts']['passed'], 1)
        self.assertEqual(mixed['counts']['skipped'], 1)

    def test_transversal_keeps_full_denominator(self):
        required = sorted(hub.ESSENTIALS)
        for mode in ('rapide', 'intermediaire', 'approfondie'):
            for count in (0, len(required)-1, len(required)):
                with self.subTest(mode=mode, count=count):
                    rows = [{'id': x, 'tcp': True, 'status': 'IDENTITY_CONFIRMED'}
                            for x in required[:count] + ['nonessential']]
                    def ok(row, timeout=None):
                        return {'id': row['id'], 'status': 'HTTP_OK'}
                    health = [] if mode == 'rapide' else [ok(row) for row in rows]
                    summary = hub.summarize({'services': rows}, [], health, mode,
                                            campaign={'verdict': 'PASS'})
                    result = dict(services=rows, links=[], health=health, summary=summary)
                    with patch.object(hub, 'validate', return_value=result), \
                            patch.object(hub, 'health_probe', side_effect=ok), \
                            patch.object(hub, 'save_report', return_value=Path('.')):
                        step = campaign._run_transversal(Path('.'), Path('.'), mode, lambda _: None)
                    full = count == len(required)
                    self.assertEqual(step['verdict'], 'PASS' if full else 'PARTIAL')
                    self.assertEqual(step['missing_essentials'], required[count:])
                    self.assertEqual(step['coverage']['services_essentiels_total'], len(required))
                    self.assertEqual(step['coverage']['services_essentiels_accessibles'], count)
                    if full:
                        self.assertEqual(step['coverage']['domaines']['sante_http'], 'PASS')

    def test_missing_duplicate_and_failed_probes(self):
        rows = [dict(id=x, tcp=True, status='IDENTITY_CONFIRMED') for x in sorted(hub.ESSENTIALS)]
        good = [dict(id=x['id'], status='HTTP_OK') for x in rows]
        def verdicts(services, health, mode='approfondie'):
            summary = hub.summarize({'services': services}, [], health, mode)
            return summary['verdict'], summary['domaines']['sante_http']
        self.assertEqual(verdicts(rows, [], 'rapide'), ('CONDITIONNEL', 'NON_EXECUTEE'))
        self.assertEqual(verdicts(rows, []), ('PARTIEL', 'PARTIAL'))
        self.assertEqual(verdicts(rows, good[:-1] + good[:1]), ('PARTIEL', 'PARTIAL'))
        self.assertEqual(verdicts(rows + rows[:1], good), ('PARTIEL', 'PARTIAL'))
        self.assertEqual(verdicts(rows, good[:-1]), ('PARTIEL', 'PARTIAL'))
        self.assertEqual(verdicts(rows, good[:-1] + [dict(good[-1], status='ERREUR_HTTP')]),
                         ('ECART', 'ECART'))
