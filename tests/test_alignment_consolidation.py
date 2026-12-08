import json, unittest, zipfile
from copy import deepcopy
from pathlib import Path
from koa_ecosystem_diag import contract_consolidation as a16, contract_discovery as d, contract_catalog as c
import test_alignment_contract_discovery as fixture

class ConsolidationTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.DiscoveryTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.f.new('contracts/candidate.schema.json',b'{"type":"object"}')
        self.f.new('docs/identical.schema.json',b'{"type":"object"}')
        self.f.new('contracts/matches.schema.json',self.f.f.file.read_bytes())
        _,self.doc=d.collect(self.f.root);self.raw=(self.f.f.reg/'contract-registry.v1.json').read_bytes()
    def test_group_and_reference_not_authority(self):
        plan=a16.build_plan(self.doc,self.raw);s=plan['summary'];self.assertEqual(s['candidate_files'],3);self.assertEqual(s['distinct_candidate_hashes'],2);self.assertEqual(s['extra_identical_occurrences'],1);self.assertEqual(s['baseline_matching_candidates'],1);self.assertEqual(plan['qualification'],'NOT_EVALUATED');self.assertEqual(s['proposed_updates'],0);self.assertEqual(plan,a16.build_plan(self.doc,self.raw));self.assertEqual(sum(g['occurrences'] for g in plan['groups']),3)
    def test_refuse_stale_and_malformed(self):
        with self.assertRaises(ValueError):a16.build_plan(self.doc,self.raw+b' ')
        broken=deepcopy(self.doc);broken['observation']['candidates'][0]['path']='../escape'
        with self.assertRaises(ValueError):a16.build_plan(broken,self.raw)
        broken=deepcopy(self.doc);broken['native_evidence_requests']=[]
        with self.assertRaises(ValueError):a16.build_plan(broken,self.raw)
    def test_gap_only_is_retained(self):
        doc=deepcopy(self.doc);obs=doc['observation'];obs['repositories'].append({'repo':'demo/gap','candidates':0,'gaps':['DIRECTORY_LIMIT']});plan=a16.build_plan(doc,self.raw);task=next(x for x in plan['queue'] if x['repo']=='demo/gap');self.assertEqual(task['priority'],3);self.assertEqual(task['candidate_count'],0)
    def test_targeted_zip_and_integrity(self):
        plan=a16.build_plan(self.doc,self.raw);p=Path(self.f.f.tmp.name)/'selected.zip';a16.write_campaign(plan,p,['demo/provider']);
        with zipfile.ZipFile(p) as z:
            m=json.loads(z.read('MANIFEST.json'));self.assertEqual([r['repo'] for r in m['owners']],['demo/provider']);self.assertNotIn('consolidation.json',z.namelist());self.assertEqual(len(z.namelist()),3)
            for n,h in m['files'].items():self.assertEqual(c.sha(z.read(n)),h)
            self.assertIn('NOT_EVALUATED',z.read(m['owners'][0]['mandate']).decode());self.assertNotIn(str(self.f.root),z.read(m['owners'][0]['mandate']).decode())
        with self.assertRaises(FileExistsError):a16.write_campaign(plan,p,['demo/provider'])
        with self.assertRaises(ValueError):a16.write_campaign(plan,p,['demo/unknown'])
    def test_campaign_all(self):
        plan=a16.build_plan(self.doc,self.raw);p=Path(self.f.f.tmp.name)/'all.zip';a16.write_campaign(plan,p)
        with zipfile.ZipFile(p) as z:
            self.assertEqual(json.loads(z.read('consolidation.json')),plan);self.assertEqual(len(json.loads(z.read('MANIFEST.json'))['owners']),len(plan['queue']))

    def test_tk_export_and_no_implicit_scan(self):
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import patch
        import time
        from koa_ecosystem_diag import contract_discovery_ui as ui
        try:root=tk.Tk()
        except tk.TclError as exc:
            if 'display' in str(exc).lower():self.skipTest('Tk display unavailable')
            raise
        self.addCleanup(root.destroy);root.withdraw();errors=[];root.report_callback_exception=lambda *e:errors.append(e)
        target=Path(self.f.f.tmp.name)/'ui.zip'
        with patch.object(ui,'collect',return_value=(self.doc['observation'],self.doc)) as collect,patch.object(ui,'latest_inventory',return_value=None),patch.object(ui.messagebox,'askyesno',return_value=True),patch.object(ui.filedialog,'asksaveasfilename',return_value=str(target)),patch.object(ui,'open_local') as opened:
            v=ui.open_discovery(root,self.f.root,embedded=True);v.pack();root.update();v.select_view('Mandats IA');root.update();collect.assert_not_called()
            v.scan_now();deadline=time.monotonic()+4
            while v.nav_state['busy'] and time.monotonic()<deadline:root.update();time.sleep(.02)
            self.assertIsNotNone(v.nav_state['plan']);collect.assert_called_once();v.select_view('Mandats IA');root.update()
            def descendants(w):
                for child in w.winfo_children():yield child;yield from descendants(child)
            def button(label):return next(x for x in descendants(v) if isinstance(x,ttk.Button) and x.cget('text')==label)
            button('Exporter campagne ZIP…').invoke();self.assertTrue(target.is_file());button('Ouvrir dossier ZIP').invoke();opened.assert_called_once_with(target.parent)
            v.select_view('Consolidation');root.update();button('Exporter consolidation').invoke();self.assertEqual(errors,[]);collect.assert_called_once();v.destroy();root.update()
