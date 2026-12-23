"""No native processes or services. Exercise local evidence and campaign summaries."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from koa_ecosystem_diag import closure, ecosystem_campaign as campaign, full_validation
from koa_ecosystem_diag import validation_hub as hub, coverage, interrepo_core
from koa_ecosystem_diag.journeys import hop_status
from koa_ecosystem_diag.qualification import summary as matrix_summary


class Obligations(unittest.TestCase):
    def setUp(self):
        self.summary = dict(expected_levels=['N13'], required_levels=['N13'], run_id='one', suite_version='test',
                            verdict='PASS', levels=[dict(id='N13', verdict='PASS')])
        self.row = dict(kind='frontiere', required=True, verdict='PASS', status='PARCOURS_CORROBORE',
                        id='ab', mode='autonome')
        self.validation = dict(documentary_aligned=True, collection_available=True,
                               cases=[self.row, dict(self.row, mode='integre')])
        self.clock = datetime.now(timezone.utc)
        self.policy = dict(strict_evidence=True, reference_revisions={'A': 'a' * 40, 'B': 'b' * 40})

    def exchange(self):
        return dict(status='PAIRE_OBSERVEE', kind='API', source='A', target='B',
                    independent_sources=True, response_ok=True, response_status='200',
                    response_provenance=True, provenance_attested=True, attempt_hash='one',
                    revision_status='ALIGNEE', observed_revisions=[['a' * 40, 'b' * 40]],
                    mode='autonome', timestamps_valid=True, digest_pinned=True,
                    occurred_at=(self.clock - timedelta(minutes=3)).isoformat(),
                    received_at=(self.clock - timedelta(minutes=2)).isoformat(),
                    responded_at=(self.clock - timedelta(minutes=1)).isoformat())

    def test_no_cross_direction_substitution(self):
        self.validation['cases'][1]['id'] = 'ba'
        value = closure.assess(self.summary, self.validation)
        self.assertEqual(value['status'], 'VALIDATIONS_RESTANTES')
        self.assertEqual(value['remaining_counts'], {'frontiere': 2})
        self.assertEqual(value['mandatory_boundaries_by_mode']['integre'], {'pass': 1, 'total': 2})

    def test_absent_or_duplicate_obligations(self):
        self.validation['expected_boundary_ids'] = ['ab', 'ba']
        self.validation['cases'].append(self.row)
        result = closure.assess(self.summary, self.validation)
        self.assertEqual(result['status'], 'VALIDATIONS_RESTANTES')
        self.assertEqual(result['mandatory_boundaries_by_mode']['autonome']['pass'], 0)
        self.assertEqual({row['status'] for row in result['remaining']}, {'RESULTAT_MANQUANT', 'RESULTAT_DUPLIQUE'})

    def test_duplicate_levels_and_required_warning_prevent_closure(self):
        for verdict in ('WARN', 'PARTIAL', 'SKIP'):
            self.summary['levels'][0]['verdict'] = verdict
            self.assertEqual(closure.assess(self.summary, self.validation)['status'], 'VALIDATIONS_RESTANTES')
        self.summary['levels'] = [dict(id='N13', verdict='PASS')] * 2
        self.assertFalse(closure.assess(self.summary, self.validation)['all_levels_reported'])

    def test_ordinary_oversized_files_are_visible_without_their_contents(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "module.py").write_text("value = 1", encoding="utf-8")
            for number in range(14):
                (root / f"catalogue-{number:02d}.json").write_bytes(b"private" * 400)
            (root / "private=hidden.json").write_bytes(b"opaque" * 500)
            scan = interrepo_core.inventory_surface("A", root, {"scan": {"max_file_bytes": 2048}})
            self.assertEqual(scan["files_scanned"], 1)
            self.assertEqual(scan["files_oversized"], 15)
            self.assertEqual(scan["files_unreadable"], 0)
            self.assertEqual(scan["boundary_scan_gap_count"], 0)
            examples = scan["file_gap_examples"]
            self.assertEqual(len(examples), 12)
            self.assertEqual(examples[0], dict(path="catalogue-00.json", reason="TAILLE",
                                                bytes=2800, limit_bytes=2048))
            self.assertNotIn("private", json.dumps(examples))
            self.assertNotIn(str(root), json.dumps(examples))
            repo = dict(repo="A", exists=True, oversized_files=15, scanned_files=1,
                        file_gap_examples=examples)
            details = full_validation.assess({"repositories": [repo]}, {}, [], {}, collected=True)
            self.assertEqual(details["required_pass"], 0)
            report = closure.assess(self.summary, details)
            gaps = report["remaining"][0]["collection_gaps"]
            self.assertEqual(gaps["examples"], examples)
            self.assertEqual(gaps["omitted_examples"], 3)
            closure.write_report(root, report)
            self.assertIn("TAILLE · catalogue-00.json", (root / "cloture.txt").read_text(encoding="utf-8"))

    def test_unreadable_example_does_not_disclose_the_exception(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sample.json").write_bytes(b"{}")
            (root / "secret=hidden.json").write_bytes(b"{}")
            with patch.object(Path, "read_text", side_effect=PermissionError("private")):
                scan = interrepo_core.inventory_surface("A", root, {})
            self.assertEqual(scan["files_unreadable"], 2)
            self.assertEqual(scan["files_oversized"], 0)
            self.assertEqual(scan["file_gap_examples"], [{"path": "sample.json", "reason": "LECTURE"}])

    def test_inventory_and_required_rows_identify_the_same_gaps(self):
        repos = [dict(repo="A", exists=True, scanned_files=1),
                 dict(repo="B", exists=True, scanned_files=1, unselected_files=1),
                 dict(repo="C", exists=False),
                 dict(repo="D", exists=True, scanned_files=0)]
        data = dict(summary=dict(inventory_repos=4, present_repos=3), repositories=repos)
        inventory = coverage.from_snapshot(data)["inventory"]
        self.assertEqual(inventory["missing_repositories"], ["C"])
        self.assertEqual(inventory["partial_repositories"], ["B", "D"])
        self.assertFalse(inventory["complete"])
        validation = full_validation.assess(data, {}, [], {}, collected=True)
        self.assertEqual(validation["required_pass"], 1)
        self.assertEqual(validation["required_total"], 4)
        report = closure.assess(self.summary, validation)
        self.assertEqual({row["id"]: row["status"] for row in report["remaining"]},
                         {"B": "COLLECTE_PARTIELLE", "C": "ABSENT", "D": "COLLECTE_PARTIELLE"})
        data = dict(summary=dict(inventory_repos=1, present_repos=1), repositories=[repos[0]])
        self.assertTrue(coverage.from_snapshot(data)["inventory"]["complete"])
        data["repositories"] = [repos[1]]
        self.assertFalse(coverage.from_snapshot(data)["inventory"]["complete"])

    def test_each_required_direction_keeps_its_contract_in_both_modes(self):
        rows = [dict(boundary_key="ab", source_repo="A", target_repo="B", contract="request/1",
                     review_status="APPROVED", observed=True, required=True)]
        obligations = [dict(boundary_key="ba", source="B", target="A", contract="receipt/1")]
        snapshot = {"documentary_scope": {"aligned": True, "obligations": obligations}}
        result = full_validation.assess(snapshot, {"relations": rows}, [], {}, collected=True)
        report = closure.assess(self.summary, result)
        self.assertEqual(report["status"], "VALIDATIONS_RESTANTES")
        self.assertEqual(report["expected_boundary_ids"], ["ab", "ba"])
        remaining = [(row["source"], row["target"], row["mode"], row["contract"])
                     for row in report["remaining"]]
        self.assertCountEqual(remaining, [(source, target, mode, contract)
            for mode in ("autonome", "integre")
            for source, target, contract in (("A", "B", "request/1"), ("B", "A", "receipt/1"))])

    def test_strict_api_cannot_opt_out_of_terminal_response(self):
        for status in ('accepted', '202'):
            hop = dict(self.exchange(), response_status=status)
            self.assertEqual(hop_status(hop, False, self.policy, self.clock)[0], 'REPONSE_NON_TERMINALE')
        hop = dict(self.exchange(), response_ok=False)
        self.assertEqual(hop_status(hop, False, self.policy, self.clock)[0], 'REPONSE_NON_VALIDEE')
        hop.update(kind='EVENT')
        self.assertEqual(hop_status(hop, False, self.policy, self.clock)[0], 'FRONTIERE_CORROBOREE')

    def test_revisions_and_age_are_rechecked(self):
        for change, expected in (
            ({'observed_revisions': []}, 'REVISION_NON_VERIFIEE'),
            ({'observed_revisions': [['a' * 40, 'c' * 40]]}, 'REVISION_INCOMPATIBLE'),
            ({'received_at': (self.clock + timedelta(hours=1)).isoformat()}, 'HORODATAGE_NON_VERIFIE'),
            ({'occurred_at': (self.clock - timedelta(days=8)).isoformat()}, 'PREUVE_EXPIREE'),
        ):
            self.assertEqual(hop_status(dict(self.exchange(), **change), True, self.policy, self.clock)[0], expected)
        self.assertEqual(hop_status(self.exchange(), True, {'strict_evidence': True}, self.clock)[0],
                         'REVISION_NON_VERIFIEE')

    def test_mode_specific_evidence_and_matched_revision(self):
        steps = [{'nodes': ['A', 'B'], 'id': 'trip', 'contract_refs': ['a/1']}]
        decisions = {'relations': [dict(boundary_key='ab', source_repo='A', target_repo='B', contract='a/1',
                                       required=True, review_status='APPROVED', observed=True)]}
        stamp = hashlib.sha256(b'trip').hexdigest()[:16]
        exchange = dict(self.exchange(), contract='a/1', hash='tx', journey_hash=stamp, response_observed=True)
        data = dict(documentary_scope=dict(aligned=True), exchanges=[exchange])
        def status():
            result = full_validation.assess(data, decisions, steps, self.policy, collected=True)
            self.assertFalse(result['global_certified'])
            return closure.assess(self.summary, result)['status']
        self.assertEqual(status(), 'VALIDATIONS_RESTANTES')
        data['exchanges'].append(dict(exchange, mode='integre'))
        self.assertEqual(status(), 'PRET_POUR_REVUE_FINALE')
        data['reference_revisions'] = [dict(repo='A', revision='a' * 40, configuration_mismatch=True)]
        self.assertEqual(status(), 'VALIDATIONS_RESTANTES')

    def test_one_mode_is_not_complete_coverage(self):
        row = dict(review_status='APPROVED', required=True, observed=True, status='PARCOURS_CORROBORE',
                   declared_journeys=1, matching_journeys=1, autonomous_journeys=1, integrated_journeys=0,
                   attested_pairs=1)
        self.assertFalse(matrix_summary([row], {'aligned': True})['required_scope_complete'])
        row['integrated_journeys'] = 1
        self.assertTrue(matrix_summary([row], {'aligned': True})['required_scope_complete'])


class ExecutionCoverage(unittest.TestCase):
    def run_plan(self, steps, output):
        with TemporaryDirectory() as temp, patch.object(campaign, 'plan', return_value=steps):
            result, _ = campaign.run(Path(temp), Path(temp), 'developpement', execute=lambda *a: output)
            return result

    def test_pending_stays_blocked(self):
        steps = [campaign.Step('a', 'one', 'test', 5), campaign.Step('b', 'two', 'later', 0, blocked='pending')]
        summary = self.run_plan(steps, campaign._result('PASS'))
        self.assertEqual(summary['verdict'], 'PARTIAL')
        self.assertEqual(summary['results']['b']['verdict'], 'BLOCKED')
        coverage = summary['execution_coverage']
        self.assertEqual(coverage['pending_by_design'], ['b'])
        self.assertEqual(coverage['passed_executable'], 1)
        self.assertIn('1/1', campaign.coverage_label(summary))
        self.assertFalse(coverage['global_certified'])

    def test_incomplete_result_and_cycle_are_not_success(self):
        step = campaign.Step('a', 'one', 'test', 5)
        self.assertEqual(self.run_plan([step], None)['results']['a']['verdict'], 'ERROR')
        cycle = campaign.Step('cycle', 'two', 'test', 5, after=('cycle',))
        self.assertEqual(self.run_plan([cycle], {})['results']['cycle']['verdict'], 'CONFIG_ERROR')
        with self.assertRaises(ValueError):
            self.run_plan([step, step], {})

    def test_unavailable_passive_campaign_is_incomplete(self):
        rows = [dict(id=x, tcp=True, status='IDENTITY_CONFIRMED') for x in hub.ESSENTIALS]
        health = [dict(id=x['id'], status='HTTP_OK') for x in rows]
        for passive in (None, {}, {'verdict': 'SKIP'}, {'verdict': 'UNKNOWN'}):
            result = hub.summarize({'services': rows}, [], health, 'approfondie', campaign=passive)
            self.assertEqual(result['verdict'], 'PARTIEL')

    def test_stale_wrong_run_or_incomplete_passive_success(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / 'runs/one/summary.json'
            level = path.parent / 'levels/N13/result.json'
            level.parent.mkdir(parents=True)
            now = datetime.now(timezone.utc)
            row = {'id': 'N13', 'result': 'levels/N13/result.json', 'verdict': 'PASS'}
            data = dict(run_id='one', started_at=now.isoformat(), ended_at=now.isoformat(),
                        selection='validation-integrale', required_levels=['N13'], expected_levels=['N13'],
                        levels=[row], cloture={'status': 'PRET_POUR_REVUE_FINALE'},
                        validation_integrale={'required_pass': 2, 'required_total': 2})
            item = dict(run_id='one', schema='levelupdiag.report.v2', level_id='N13', verdict='PASS')
            level.write_text(json.dumps(item), encoding='utf-8')
            with patch.object(hub, 'load_config', return_value={'_control': root}), \
                    patch.object(hub, 'load_manifest', return_value={}), \
                    patch.object(hub, 'resolve_campaign', return_value=[{'id': 'N13', 'required': True}]):
                def check(value):
                    hub._verify_passive_success(value, path, root, root, now)
                check(data)
                for change in ({'levels': []}, {'started_at': (now - timedelta(days=7)).isoformat()},
                               {'validation_integrale': {'required_pass': 1, 'required_total': 2}}):
                    with self.assertRaises(ValueError):
                        check(dict(data, **change))
                level.write_text(json.dumps(dict(item, run_id='other')), encoding='utf-8')
                with self.assertRaises(ValueError):
                    check(data)
