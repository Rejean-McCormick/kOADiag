"""A2/A3 tests use local fixtures only; no network or owner execution."""
import json, tempfile, unittest, hashlib, shutil, subprocess
from pathlib import Path
from unittest.mock import patch
from koa_ecosystem_diag.version_inventory import observe, Cancelled
from koa_ecosystem_diag.alignment_analysis import analyse, constraint_result, propagation, ordered_actions, load_reference, stable_id
from koa_ecosystem_diag.alignment_cli import validate_analysis, save, cli
from koa_ecosystem_diag import boundary_registry

class AnalysisTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root=Path(t.name).resolve(); self.reg=self.root/'registry'; self.reg.mkdir(); self.tool=self.root/'tool'; self.tool.mkdir(); self.entries=[]
        self.write_registry()
    def write_registry(self):
        (self.reg/'repositories.json').write_text(json.dumps(self.entries))
        (self.reg/'companion-tools.v1.json').write_text(json.dumps({'format':'koa.ecosystem.companion-tools.v1','repositories':[]}))
    def repo(self,name,version='1.0.0',deps=None):
        rid='demo/'+name; p=self.root/name; p.mkdir(); self.entries.append({'github_repo':rid,'local_root':'C:\\mycode\\'+name}); self.write_registry()
        self.write_package(p,name,version,deps); return p
    def write_package(self,p,name,version,deps=None):
        (p/'package.json').write_text(json.dumps({'name':name,'version':version,'dependencies':deps or {}}))
    def git(self,p,*args):
        subprocess.run(['git','-C',str(p),*args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def init(self,p):
        if not shutil.which('git'): self.skipTest('Git unavailable')
        for a in [('init','-b','main'),('config','user.email','fixture@example.invalid'),('config','user.name','Fixture'),('remote','add','origin','https://github.com/demo/'+p.name+'.git'),('add','.'),('commit','-m','initial')]: self.git(p,*a)
    def scan(self,ref=None):
        inv,det=observe(self.root,registry=self.reg)
        a=analyse(self.root,inv,det,registry=self.reg,reference=ref,tool=self.tool)
        validate_analysis(inv,*a); return inv,det,a
    def approve(self,a,edge_index=0):
        e=a[0]['edges'][edge_index]; info=a[2]['observations'][e['edge_id']]
        (self.tool/'koa-alignment-reviews.local.json').write_text(json.dumps({'format':'koa.alignment.local-reviews.v1','reviews':[{'edge_id':e['edge_id'],'rule_sha256':info['rule_sha256'],'review':'APPROVED','required':True}]}))
        return e['edge_id']
    def test_constraint_dialects(self):
        self.assertEqual(constraint_result('PEP440','>=1,<2','1.2.3'),'SATISFIED')
        self.assertEqual(constraint_result('PEP440','>=1,<2','2.0.0'),'VIOLATED')
        self.assertEqual(constraint_result('PEP440','???','2.0'),'UNKNOWN')
        self.assertEqual(constraint_result('SEMVER','1.2.3','1.2.3+build'),'SATISFIED')
        self.assertEqual(constraint_result('SEMVER','^1.2.3','2.0.0'),'UNKNOWN')
        self.assertEqual(constraint_result('SEMVER','1.2.3-01','1.2.3-01'),'UNKNOWN')
        self.assertEqual(constraint_result('OPAQUE','x','y'),'UNKNOWN')
    def test_candidate_then_approved_violation(self):
        p=self.repo('provider','2.0.0'); c=self.repo('consumer',deps={'provider':'1.0.0'}); self.init(p); self.init(c)
        inv,det,a=self.scan(); e=a[0]['edges'][0]; self.assertEqual(e['review'],'UNREVIEWED'); self.assertEqual(a[1]['results'][0]['status'],'UNKNOWN'); self.assertEqual(a[2]['observations'][e['edge_id']]['constraint_result'],'VIOLATED')
        self.approve(a); _,_,b=self.scan(); self.assertEqual(b[1]['results'][0]['status'],'MISALIGNED'); self.assertEqual(b[1]['actions'][0]['kind'],'ADAPT')
        self.write_package(c,'consumer','1.0.0',{'provider':'2.0.0'}); _,_,d=self.scan(); self.assertEqual(d[0]['edges'][0]['review'],'UNREVIEWED'); self.assertTrue(any(g['code']=='LOCAL_REVIEW_STALE' for g in d[2]['gaps']))
    def test_approved_match_never_green(self):
        p=self.repo('provider'); c=self.repo('consumer',deps={'provider':'1.0.0'}); self.init(p); self.init(c); _,_,a=self.scan(); self.approve(a)
        _,_,b=self.scan(); self.assertEqual(b[1]['results'][0]['status'],'REVALIDATE'); self.assertEqual(b[1]['results'][0]['evidence'],[])
    def test_transitive_reference(self):
        p=self.repo('a'); self.repo('b',deps={'a':'1.0.0'}); self.repo('c',deps={'b':'1.0.0'}); self.repo('other')
        i,d,a=self.scan(); self.write_package(p,'a','2.0.0'); _,_,b=self.scan((i,d,a[2])); x=b[2]
        self.assertIn('VERSION_CHANGED',x['changes']['demo/a']); self.assertEqual(set(x['potential_impacts']),{'demo/b','demo/c'}); self.assertEqual(len(x['potential_impacts']['demo/c']['demo/a']),2)
        self.assertNotIn('demo/other',x['potential_impacts'])
    def test_ambiguous_provider(self):
        self.repo('a'); b=self.repo('b'); self.write_package(b,'a','1.0.0'); self.repo('c',deps={'a':'1.0.0'}); _,_,a=self.scan()
        self.assertFalse(a[0]['edges']); self.assertTrue(any(g['code']=='AMBIGUOUS_PACKAGE' for g in a[2]['gaps']))
    def test_contextual_not_propagated(self):
        p=self.repo('a'); c=self.repo('b'); (c/'package.json').write_text(json.dumps({'name':'b','version':'1.0.0','optionalDependencies':{'a':'1.0.0'}})); i,d,a=self.scan(); self.write_package(p,'a','2.0.0'); _,_,b=self.scan((i,d,a[2])); self.assertFalse(b[2]['potential_impacts'])
    def test_identity_unverified_never_red(self):
        self.repo('a','2.0.0'); self.repo('b',deps={'a':'1.0.0'}); _,_,a=self.scan(); self.approve(a); _,_,b=self.scan(); self.assertEqual(b[1]['results'][0]['status'],'UNKNOWN')
    def test_flow_not_reversed(self):
        p=self.repo('a'); self.repo('b'); row={'boundary_key':boundary_registry.key_for('a','b','x'),'source_repo':'a','target_repo':'b','contract':'x','review_status':'APPROVED','required':True}
        (self.tool/boundary_registry.FILENAME).write_text(json.dumps({'schema':boundary_registry.SCHEMA,'relations':[row]}))
        i,d,a=self.scan(); self.write_package(p,'a','2.0.0'); _,_,b=self.scan((i,d,a[2])); self.assertFalse(b[0]['edges']); self.assertFalse(b[2]['potential_impacts']); self.assertEqual(b[2]['historical_flows'][0]['status'],'REVALIDATE')
    def test_ik_pin_comparison(self):
        p=self.repo('Interaction-Kernel'); c=self.repo('Daat'); base=c/'contracts/owners/ik'; base.mkdir(parents=True); up=p/'contracts/schemas'; up.mkdir(parents=True)
        f='envelope.schema.json'; expected=hashlib.sha256(b'one').hexdigest(); (base/f).write_bytes(b'one'); (up/f).write_bytes(b'one'); (base/'SHA256SUMS.json').write_text(json.dumps({'algorithm':'sha256','files':{f:expected}})); self.init(p); self.init(c)
        i,d,a=self.scan(); pin=next(e for e in a[0]['edges'] if e['capability'].startswith('ik-pin:')); eid=pin['edge_id']; self.assertEqual(a[2]['observations'][eid]['pin_result'],'MATCH'); self.approve(a,a[0]['edges'].index(pin))
        (up/f).write_bytes(b'two'); _,_,b=self.scan((i,d,a[2])); self.assertEqual(b[2]['observations'][eid]['pin_result'],'OWNER_DIFFERS'); self.assertEqual(b[1]['results'][0]['status'],'REVALIDATE')
        (base/f).write_bytes(b'three'); _,_,z=self.scan(); self.assertEqual(z[1]['results'][0]['status'],'MISALIGNED')
    def test_reference_export_digest_and_no_overwrite(self):
        self.repo('a'); i,d,a=self.scan(); run=save(i,d,self.root/'export',analysis=a); self.assertEqual(load_reference(run)[0],i)
        sums=json.loads((run/'SHA256SUMS.json').read_text()); self.assertEqual(len(sums),5)
        for n,h in sums.items(): self.assertEqual(hashlib.sha256((run/n).read_bytes()).hexdigest(),h)
        with self.assertRaises(FileExistsError): save(i,d,self.root/'export',analysis=a)
        (run/'inventory.json').write_text('{}');
        with self.assertRaisesRegex(ValueError,'DIGEST'): load_reference(run)
    def test_old_a1_reference(self):
        self.repo('a'); i,d,a=self.scan(); run=save(i,d,self.root/'old'); self.assertIsNone(load_reference(run)[2])
    def test_cycle_plan(self):
        self.repo('a',deps={'b':'1.0.0'}); self.repo('b',deps={'a':'1.0.0'}); _,_,a=self.scan(); self.assertEqual(a[2]['coordination_cycles'],[['demo/a','demo/b']]); self.assertTrue(all(not x['depends_on'] for x in a[1]['actions']))
    def test_provider_first(self):
        self.repo('a'); self.repo('b',deps={'a':'1.0.0'}); self.repo('c',deps={'b':'1.0.0'}); _,_,a=self.scan(); self.assertEqual([x['owner'] for x in a[1]['actions']],['demo/b','demo/c'])
    def test_changed_manifest_invalidates(self):
        p=self.repo('a'); self.repo('b',deps={'a':'1.0.0'}); i,d=observe(self.root,registry=self.reg); self.write_package(p,'a','2.0.0'); a=analyse(self.root,i,d,registry=self.reg,tool=self.tool); self.assertTrue(any(g['code']=='INPUT_CHANGED_OR_IDENTITY_UNVERIFIED' for g in a[2]['gaps']))
    def test_cancel(self):
        self.repo('a'); i,d=observe(self.root,registry=self.reg)
        with self.assertRaises(Cancelled): analyse(self.root,i,d,registry=self.reg,tool=self.tool,stop=lambda:True)
    def test_cli_analyze(self):
        import io,contextlib
        self.repo('a'); out=io.StringIO()
        with contextlib.redirect_stdout(out): code=cli(['analyze','--root',str(self.root),'--registry',str(self.reg),'--json'])
        self.assertEqual(code,10); self.assertEqual(json.loads(out.getvalue())['report']['coverage'],'PARTIAL')
    def test_removed_dependency_is_gap(self):
        self.repo('a'); c=self.repo('b',deps={'a':'1.0.0'}); i,d,a=self.scan(); self.write_package(c,'b','1.0.0'); _,_,b=self.scan((i,d,a[2])); self.assertEqual(len(b[2]['retired_dependencies']),1)

if __name__=='__main__': unittest.main()
