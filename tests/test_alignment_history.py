"""A4/A5 tests, local synthetic data, no owner actions."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from koa_ecosystem_diag.alignment_history import (archive, list_runs, latest_reference, load_run, compare, simulate, matrix_data, create_baseline, csv_export, history_directory, load_baseline)
from koa_ecosystem_diag.alignment_cli import cli
import test_alignment_analysis as fixtures


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.AnalysisTest('test_cancel'); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.f=self.fixture; self.base=self.f.root/'archive'; self.p=self.f.repo('a'); self.f.repo('b',deps={'a':'1.0.0'}); self.f.repo('c',deps={'b':'1.0.0'})
        self.i,self.d,self.a=self.f.scan(); self.run=archive(self.base,(self.i,self.d),self.a)
    def test_restart_and_scope(self):
        self.assertEqual(latest_reference(self.base),(self.i,self.d,self.a[2])); self.assertEqual(list_runs(self.base),[self.run])
        self.assertEqual(load_run(self.run),((self.i,self.d),self.a))
        self.assertNotEqual(history_directory(self.f.root),history_directory(self.f.root/'other'))
        with self.assertRaises(FileExistsError): archive(self.base,(self.i,self.d),self.a)
    def test_corrupt_report_is_rejected(self):
        (self.run/'report.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'DIGEST'): latest_reference(self.base)
    def test_simulation_isolated(self):
        snapshot=deepcopy((self.i,self.d,self.a)); before={p.name:p.read_bytes() for p in self.run.iterdir()}
        component=next(c['id'] for c in self.i['components'] if c['repo_id']=='demo/a' and c['component_kind']!='repository')
        sim=simulate((self.i,self.d),self.a,component,'2.0.0'); self.assertEqual(sim['mode'],'SIMULATION'); self.assertEqual(sim['direct'][0]['hypothetical_constraint'],'VIOLATED')
        self.assertEqual(set(sim['potential_impacts']),{'demo/b','demo/c'}); self.assertEqual(len(sim['potential_impacts']['demo/c']['demo/a']),2)
        self.assertEqual(snapshot,(self.i,self.d,self.a)); self.assertEqual(before,{p.name:p.read_bytes() for p in self.run.iterdir()}); self.assertEqual(list_runs(self.base),[self.run]); self.assertEqual(sim['qualification'],'NOT_EVALUATED')
    def test_repository_simulation_does_not_guess_version(self):
        self.assertEqual(simulate((self.i,self.d),self.a,'demo/a','2.0')['direct'][0]['hypothetical_constraint'],'UNKNOWN')
    def test_matrix_direction_and_empty(self):
        ids,cells=matrix_data((self.i,self.d),self.a); self.assertEqual(ids,['demo/a','demo/b','demo/c']); self.assertIn(('demo/b','demo/a'),cells); self.assertNotIn(('demo/a','demo/b'),cells)
        self.assertEqual(matrix_data((self.i,self.d),None),(ids,{}))
    def test_compare_arbitrary_history(self):
        self.f.write_package(self.p,'a','2.0.0'); i,d,a=self.f.scan(); run=archive(self.base,(i,d),a)
        diff=compare(load_run(self.run),load_run(run)); self.assertIn('VERSION_CHANGED',diff['changes']['demo/a']); self.assertIn('demo/c',diff['potential_impacts']); self.assertEqual(diff['qualification'],'NOT_EVALUATED'); self.assertEqual(latest_reference(self.base)[0],i)
        self.assertEqual(compare(load_run(run),load_run(self.run))['before'],i['run_id'])
    def test_candidate_only(self):
        p=create_baseline(self.base,self.run,'essai'); b=json.loads(p.read_text()); self.assertEqual(b['state'],'CANDIDATE'); self.assertEqual(b['qualification'],'NOT_EVALUATED'); self.assertEqual(b['run_id'],self.i['run_id']); self.assertEqual(list_runs(self.base),[self.run]); self.assertEqual(len(b['report_sha256']),64); self.assertEqual(load_baseline(self.base,p),b)
        b['state']='QUALIFIED'; p.write_text(json.dumps(b));
        with self.assertRaisesRegex(ValueError,'BASELINE_FORMAT'): load_baseline(self.base,p)
    def test_csv_no_overwrite_formula(self):
        i=deepcopy(self.i); next(c for c in i['components'] if c['positions']['local'] and c['positions']['local']['version'])['positions']['local']['version']='=1+1'
        out=self.base/'table.csv'; csv_export(out,(i,self.d),self.a); self.assertIn("'=1+1",out.read_text(encoding='utf-8-sig'))
        with self.assertRaises(FileExistsError): csv_export(out,(i,self.d),self.a)
    def test_cli_simulate(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out): rc=cli(['simulate','--run',str(self.run),'--component','demo/a'])
        self.assertEqual(rc,10); self.assertEqual(json.loads(out.getvalue())['mode'],'SIMULATION')
    def test_old_a1_archive_readable(self):
        from koa_ecosystem_diag.alignment_cli import save
        p=save(self.i,self.d,self.f.root/'old'); self.assertIsNone(load_run(p)[1]); self.assertIsNone(compare(load_run(p),load_run(self.run))['added_dependencies'])
        with self.assertRaisesRegex(ValueError,'BASELINE_REQUIRES_LOCAL_ARCHIVE'): create_baseline(self.base,p,'old')
        with self.assertRaisesRegex(ValueError,'ANALYSIS_REQUIRED'): create_baseline(p.parent,p,'old')
    def test_simulation_not_archived(self):
        i=deepcopy(self.i); i['mode']='SIMULATION'
        with self.assertRaisesRegex(ValueError,'OBSERVATION_ONLY'): archive(self.base,(i,self.d),self.a)
    def test_cli_archive_and_history(self):
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.f.root/'profile')}),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            args=['analyze','--root',str(self.f.root),'--registry',str(self.f.reg),'--archive']
            self.assertEqual(cli(args),10); base=history_directory(self.f.root); first=list_runs(base)[0]; self.assertEqual(cli(args),10); self.assertEqual(len(list_runs(base)),2); _,a=load_run(list_runs(base)[0]); self.assertEqual(a[2]['reference_run_id'],first.name)


