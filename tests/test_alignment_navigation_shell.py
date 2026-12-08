"""A14 archive-only navigation and direct routes (no native commands)."""
import importlib.machinery, importlib.util, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from koa_ecosystem_diag.alignment_history import archive
from koa_ecosystem_diag.alignment_qualification import private_base
from koa_ecosystem_diag.navigation_shell_ui import archive_snapshot
from koa_ecosystem_diag.alignment_operations import DEFAULT
import test_alignment_analysis as fixture

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.AnalysisTest('test_cancel');self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
        self.f.repo('a');self.f.repo('b',deps={'a':'1.0.0'});i,d,a=self.f.scan();self.run=archive(private_base(self.f.root),(i,d),a)
    def test_read_only_scoped_archive(self):
        before={p.name:p.read_bytes() for p in self.run.iterdir()}
        path,result,analysis=archive_snapshot(self.f.root)
        self.assertEqual(path,self.run);self.assertEqual(result[0]['run_id'],path.name);self.assertEqual(analysis[2]['qualification'],'NOT_EVALUATED')
        self.assertIsNone(archive_snapshot(self.f.root/'other'));self.assertEqual(before,{p.name:p.read_bytes() for p in self.run.iterdir()})
    def test_corrupt_latest_refused(self):
        (self.run/'report.json').write_text('{}',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'DIGEST'):archive_snapshot(self.f.root)
    def test_missing_root_refused(self):
        with self.assertRaisesRegex(ValueError,'ROOT_REQUIRED'):archive_snapshot('')
    def test_tk_archive_routes_and_shared_settings(self):
        import tkinter as tk
        from koa_ecosystem_diag import alignment_ui, contract_catalog_ui, contract_discovery_ui
        src=Path(__file__).resolve().parents[1]/'Diagnostic-kOA-Digital-Ecosystem.pyw'
        spec=importlib.util.spec_from_loader('koa_nav_shell',importlib.machinery.SourceFileLoader('koa_nav_shell',str(src)));mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        with patch('koa_ecosystem_diag.alignment_operations_ui.load_settings',return_value=DEFAULT),patch.object(alignment_ui,'observe') as obs,patch.object(contract_catalog_ui,'observe') as cat,patch.object(contract_discovery_ui,'collect') as disc:
            try: app=mod.App()
            except tk.TclError as exc:
                if 'display' in str(exc).lower():self.skipTest('Affichage Tk indisponible')
                raise
            self.addCleanup(app.destroy);errors=[];app.report_callback_exception=lambda *args:errors.append(args)
            app.rootvar.set(str(self.f.root));app.update();app.home_page.refresh();app.update()
            self.assertEqual(app.main_tabs.select(),str(app.home_page));self.assertEqual(len(app.home_page.tree.get_children()),2);self.assertIn('ARCHIVE',app.home_page.status.get());self.assertIsNone(app.alignment_page.result)
            app.navigate('mandates');app.update();ws=app.contracts_page;v=ws.discovery
            self.assertEqual(app.main_tabs.select(),str(ws));self.assertEqual(ws.notebook.select(),str(v))
            app.navigate('matrix');app.update();self.assertIs(v,ws.discovery)
            app.navigate('settings');app.update();self.assertEqual(app.main_tabs.select(),str(app.settings_page));self.assertEqual(app.settings_page.tabs.select(),str(app.settings_page.monitor))
            app.navigate('sync');app.update();self.assertEqual(app.settings_page.tabs.select(),str(app.settings_page.audit))
            app.navigate('reports');app.update();self.assertEqual(app.main_tabs.select(),str(app.reports_page))
            app.navigate('owner-evidence');app.update();self.assertEqual(app.main_tabs.select(),str(app.owner_evidence_page));self.assertIsNone(app.owner_evidence_page.data)
            app.navigate('qualification');app.update();self.assertEqual(app.main_tabs.select(),str(app.qualification_gate_page));self.assertIsNone(app.qualification_gate_page.data);self.assertFalse(app.qualification_gate_page.busy)
            app.navigate('e2e');app.update();self.assertEqual(app.main_tabs.select(),str(app.e2e_planning_page));self.assertIsNone(app.e2e_planning_page.data)
            app.open_advanced(app.tab_levels);app.update();self.assertEqual(app.advanced_choice.get(),'Niveaux LevelUpDiag');self.assertTrue(app.legacy_panels[0].winfo_manager())
            app.navigate('home');app.update();self.assertFalse(app.legacy_panels[0].winfo_manager());self.assertEqual(len(app.home_page.tree.get_children()),2)
            app.rootvar.set(str(self.f.root/'other'));app.update();self.assertFalse(app.home_page.valid());self.assertEqual(len(app.home_page.tree.get_children()),0)
            obs.assert_not_called();cat.assert_not_called();disc.assert_not_called();self.assertEqual(errors,[])
