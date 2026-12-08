"""A13 navigation and export regression tests; no owner commands or network."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

from koa_ecosystem_diag.report_actions_ui import latest_report, report_file, zip_report
from koa_ecosystem_diag.alignment_sync_ui import read_automatic, write_automatic, auto_path
from koa_ecosystem_diag.alignment_operations import DEFAULT
from koa_ecosystem_diag.alignment_qualification import private_base


class NavigationFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.root=self.base/'root';self.root.mkdir()
        self.env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.base/'private')});self.env.start();self.addCleanup(self.env.stop)

    def test_zip_only_selected_report_and_sidecar(self):
        folder=private_base(self.root)/'mandates';folder.mkdir(parents=True)
        p=folder/'one.json';p.write_bytes(b'{"test":1}');p.with_suffix('.md').write_bytes(b'mandate')
        (folder/'unrelated.json').write_bytes(b'private')
        target=self.base/'export.zip';zip_report(private_base(self.root),p,target,markdown=True)
        with zipfile.ZipFile(target) as z:self.assertEqual(set(z.namelist()),{'one.json','one.md'});self.assertEqual(z.read('one.json'),p.read_bytes())
        original=target.read_bytes()
        with self.assertRaises(FileExistsError):zip_report(private_base(self.root),p,target)
        self.assertEqual(target.read_bytes(),original)

    def test_outside_and_nonreports_refused(self):
        p=self.base/'outside.json';p.write_text('{}')
        self.assertRaises(ValueError,report_file,private_base(self.root),p)
        base=private_base(self.root);base.mkdir(parents=True);p=base/'other.exe';p.write_bytes(b'no')
        self.assertRaises(ValueError,report_file,base,p)
        self.assertIsNone(latest_report(base,('discovery-reviews',)))
        folder=base/'discovery-reviews';folder.mkdir();p=folder/'report.json';p.write_text('{}')
        self.assertEqual(latest_report(base,('discovery-reviews',)),p)

    def test_sync_authorization_not_scheduler(self):
        self.assertFalse(read_automatic(self.root,False))
        self.assertTrue(read_automatic(self.root,True)) # old explicit A9 opt-in
        write_automatic(self.root,False);self.assertFalse(read_automatic(self.root,True))
        write_automatic(self.root,True);self.assertTrue(read_automatic(self.root,True))
        self.assertFalse(read_automatic(self.root,False))
        auto_path(self.root).write_text('{"automatic":"true"}',encoding='utf-8')
        self.assertRaises(ValueError,read_automatic,self.root,True)


class NavigationTkTests(unittest.TestCase):
    def test_direct_route_and_manual_scan_export(self):
        import tkinter as tk
        from koa_ecosystem_diag import contract_catalog_ui, contract_discovery_ui
        from koa_ecosystem_diag.report_actions_ui import ReportActions
        import test_alignment_contract_discovery as fixture
        f=fixture.DiscoveryTests();f.setUp();self.addCleanup(f.doCleanups)
        source=Path(__file__).resolve().parents[1]/'Diagnostic-kOA-Digital-Ecosystem.pyw'
        spec=importlib.util.spec_from_loader('koa_nav_gui',importlib.machinery.SourceFileLoader('koa_nav_gui',str(source)))
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        original=contract_discovery_ui.collect
        def descendants(w):
            for c in w.winfo_children():
                yield c;yield from descendants(c)
        def button(w,text):
            return next(c for c in descendants(w) if isinstance(c,tk.ttk.Button) and c.cget('text')==text)
        with patch('koa_ecosystem_diag.alignment_operations_ui.load_settings',return_value=DEFAULT),patch.object(contract_catalog_ui,'observe') as a,patch.object(contract_discovery_ui,'collect',wraps=original) as b:
            try:app=mod.App()
            except tk.TclError as exc:
                if 'display' in str(exc).lower():self.skipTest('Affichage Tk indisponible')
                raise
            self.addCleanup(app.destroy)
            errors=[];app.report_callback_exception=lambda *e:errors.append(e)
            app.rootvar.set(str(f.root));app.update()
            app.main_tabs.select(app.contracts_page);app.update()
            ws=app.contracts_page;self.assertEqual(len(ws.views),2);self.assertFalse(ws.busy)
            a.assert_not_called();b.assert_not_called()
            # Navigate away/back; same workspace and no observation.
            v=ws.discovery;app.main_tabs.select(app.alignment_page);app.update();app.main_tabs.select(ws);app.update();self.assertIs(ws.discovery,v);b.assert_not_called()
            button(v,'Observer les dépôts').invoke();self.assertTrue(ws.busy)
            button(v,'Observer les dépôts').invoke()
            end=time.monotonic()+15
            while ws.busy and time.monotonic()<end:app.update();time.sleep(.03)
            self.assertFalse(ws.busy);self.assertEqual(b.call_count,1);self.assertIsNotNone(v.nav_state['dossier'])
            button(v,'Exporter revue + mandats IA').invoke();app.update()
            report=next(c for c in descendants(v) if isinstance(c,ReportActions));self.assertTrue(report.path.is_file());data=json.loads(report.path.read_text(encoding='utf-8'));self.assertEqual(data['observation']['qualification'],'NOT_EVALUATED')
            with patch('koa_ecosystem_diag.report_actions_ui.open_local') as opened:
                button(report,'Ouvrir le dossier').invoke();opened.assert_called_once_with(report.path.parent)
            # Changing root does not relabel or export old results as belonging to the new root.
            app.rootvar.set(str(f.root/'different'));app.update();self.assertFalse(ws.allowed());self.assertIs(ws.discovery,v)
            app.rootvar.set(str(f.root));app.update();self.assertTrue(ws.allowed());self.assertEqual(errors,[])
            self.assertFalse(app.verdict.winfo_manager())
            app.main_tabs.select(app.campaign_page);app.update();self.assertTrue(app.verdict.winfo_manager())
