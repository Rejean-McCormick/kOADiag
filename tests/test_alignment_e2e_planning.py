import json, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
from koa_ecosystem_diag import e2e_planning as p, boundary_registry as b, ik_e2e
from koa_ecosystem_diag.alignment_analysis import digest
from koa_ecosystem_diag.alignment_sync import scope_id
from koa_ecosystem_diag.version_inventory import REGISTRY

class PlanningTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)/'root';self.root.mkdir();self.tool=Path(tmp.name)/'tool';self.tool.mkdir()
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(Path(tmp.name)/'private')});env.start();self.addCleanup(env.stop)
        reg=self.root/REGISTRY;reg.mkdir(parents=True)
        (reg/'repositories.json').write_text(json.dumps([{'github_repo':'demo/'+n,'local_root':'C:\\mycode\\'+n+'\\'+n} for n in ('Konnaxion','Orgo')]))
        (reg/'companion-tools.v1.json').write_text(json.dumps({'format':'koa.ecosystem.companion-tools.v1','repositories':[]}))
        self.rows=[dict(boundary_key=b.key_for(*k),source_repo=k[0],target_repo=k[1],contract=k[2],review_status='APPROVED',required=True) for k in p.ROUTES]
        self.save();self.kit=self.root/ik_e2e.OFFICIAL_SCRIPT;self.kit.parent.mkdir(parents=True);self.kit.write_text('# fixture; never executed')
    def save(self): (self.tool/b.FILENAME).write_text(json.dumps({'schema':b.SCHEMA,'relations':self.rows}))
    def test_dynamic_and_no_execution(self):
        with patch.object(ik_e2e,'run_e2e') as run,patch.object(ik_e2e,'preflight') as pre:
            d=p.plan(self.root,self.tool);self.assertEqual(len(d['scenarios']),4);self.assertTrue(d['ik_route_available']);self.assertEqual(d['qualification'],'NOT_EVALUATED');self.assertEqual(sum(r['route_status']=='OWNER_SCENARIO_REQUIRED' for r in d['scenarios']),2);run.assert_not_called();pre.assert_not_called()
        self.rows.append(dict(boundary_key=b.key_for('new','another','test'),source_repo='new',target_repo='another',contract='test',review_status='APPROVED',required=True));self.save();self.assertEqual(p.plan(self.root,self.tool)['scenarios'][-1]['scenario'],'UNMAPPED_REQUIRED_FLOW')
    def test_rejected_optional_and_missing_kit(self):
        self.rows[0].update(review_status='REJECTED',required=None);self.save();d=p.plan(self.root,self.tool);self.assertFalse(d['ik_route_available']);self.assertEqual(len(d['scenarios']),3)
        self.kit.unlink();self.assertIsNone(p.plan(self.root,self.tool)['kit_sha256'])
    def test_context_scope_and_changed_boundary(self):
        d=p.plan(self.root,self.tool);bid=self.rows[0]['boundary_key'];ctx={'boundary_id':bid,'boundary_sha256':d['boundary_sha256']};a={'format':'koa.qualification-readiness.v1','scope':scope_id(self.root),'qualification':'NOT_EVALUATED','run_id':'fixture','as_of':'fixture','flows':[{'id':bid,'state':'READY_FOR_E2E','context':ctx,'context_sha256':digest(ctx)}]}
        self.assertEqual(p.plan(self.root,self.tool,a)['scenarios'][0]['readiness_at_assessment'],'READY_FOR_E2E')
        self.rows[1]['comment']='changed';self.save();self.assertEqual(p.plan(self.root,self.tool,a)['scenarios'][0]['readiness_at_assessment'],'UNVERIFIED')
        a['scope']='foreign';self.assertRaises(ValueError,p.plan,self.root,self.tool,a)
    def test_export_immutable_private(self):
        d=p.plan(self.root,self.tool);f=p.export(self.root,d);self.assertEqual(f,p.export(self.root,d));self.assertEqual(json.loads(f.read_bytes()),d);self.assertNotIn(str(self.root),f.read_text());self.assertRaises(ValueError,p.export,self.root/'other',d)
    def test_tampered_identity(self):
        self.rows[0]['target_repo']='other';self.save();self.assertRaisesRegex(ValueError,'BOUNDARY_IDENTITY',p.plan,self.root,self.tool)
    def test_tk_manual_plan_and_shortcut(self):
        import tkinter as tk
        from types import SimpleNamespace
        from unittest.mock import Mock
        from koa_ecosystem_diag.e2e_planning_ui import E2EPlanningPage
        try: app=tk.Tk()
        except tk.TclError as exc:
            if 'display' in str(exc).lower():self.skipTest('Display unavailable')
            raise
        self.addCleanup(app.destroy);app.withdraw();app.rootvar=tk.StringVar(app,value=str(self.root));app.qualification_gate_page=SimpleNamespace(data=None,busy=False,context=str(self.root));app.navigate=Mock();app.open_advanced=Mock();app.tab_validation=object();app.hub_views=Mock();app.hub_ik=object()
        page=E2EPlanningPage(app,app,self.tool);page.pack();self.assertIsNone(page.data)
        with patch.object(ik_e2e,'run_e2e') as run,patch.object(ik_e2e,'preflight') as pre:
            page.prepare();self.assertEqual(len(page.tree.get_children()),4);page.open_ik();app.open_advanced.assert_called_once_with(app.tab_validation);app.hub_views.select.assert_called_once_with(app.hub_ik)
            self.kit.write_text('# changed');page.open_ik();self.assertIsNone(page.data);self.assertEqual(app.open_advanced.call_count,1)
            page.prepare();page.export();self.assertTrue(page.reports.path.is_file());app.rootvar.set(str(self.root/'other'));self.assertIsNone(page.data);self.assertIsNone(page.reports.path);run.assert_not_called();pre.assert_not_called()
