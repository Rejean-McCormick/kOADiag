"""A18 fixture evidence is synthetic. Real local Git identity regression."""
import io,json,subprocess,unittest,zipfile,shutil
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from koa_ecosystem_diag import qualification_gate as g, owner_evidence as e, contract_catalog as c, contract_discovery as d, contract_consolidation as a16, boundary_registry as b, qualification_gate_sync as s
import test_alignment_contract_catalog as fixture

class GateTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.CatalogTest();self.f.setUp();self.addCleanup(self.f.doCleanups);self.root=self.f.root
        self.tool=self.root/'tool';self.tool.mkdir();self.patcher=patch('koa_ecosystem_diag.alignment_analysis.TOOL',self.tool);self.patcher.start();self.addCleanup(self.patcher.stop)
        (self.f.reg/'contract-discovery-policy.v1.json').write_bytes(a16.encoded({'format':'koa.contract-discovery-policy.v1','authorities':dict.fromkeys(['INTERNAL_INTERACTION','EXTERNAL_INTEGRATION','GOVERNANCE_REFERENCE'],'demo/provider'),'logical_endpoints':[]}))
        self.flow={'boundary_key':b.key_for('consumer','provider','fixture/1.0'),'source_repo':'consumer','target_repo':'provider','contract':'fixture/1.0','review_status':'APPROVED','required':True}
        (self.tool/b.FILENAME).write_bytes(a16.encoded({'schema':b.SCHEMA,'relations':[self.flow]}))
        if not shutil.which('git'):self.skipTest('Git unavailable')
        for path in (self.f.p,self.f.q):
            (path/'test_native.py').write_bytes(b'# Synthetic fixture test definition\n')
            for args in [('init','-b','main'),('config','user.email','fixture@example.invalid'),('config','user.name','Fixture'),('config','core.autocrlf','false'),('remote','add','origin','https://github.com/demo/'+path.name+'.git'),('add','.'),('commit','-m','fixture')]:self.git(path,*args)
    def git(self,path,*args):subprocess.run(['git','-C',str(path),*args],check=True,capture_output=True)
    def make_campaign(self,data):
        _,doc=d.collect(self.root)
        for t in doc['native_evidence_requests']:t['inventory_revision_context']=data['repositories'][t['repo']]['revision']
        plan=a16.build_plan(doc,(self.f.reg/'contract-registry.v1.json').read_bytes());p=Path(self.f.tmp.name)/'a16.zip';a16.write_campaign(plan,p);h=c.sha(p.read_bytes());e.register_campaign(self.root,p,h);return h
    def make_return(self,ch,rid,ctx,verdict='PASS',bound=True):
        ph,p=e.get_campaign(self.root,ch)[rid];native=next(i for i,v in e.request_items(p).items() if v['kind']=='NATIVE_PROOF_REQUEST');key=Ed25519PrivateKey.generate();pub=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw);fp=c.sha(pub);e.enroll(self.root,rid,pub.hex(),fp)
        art=a16.encoded({'format':'koa.flow-test-attestation.v1','contexts':[g.digest(ctx) if bound else 'a'*64],'report':'Synthetic fixture only'});ah=c.sha(art);log=b'fixture log';lh=c.sha(log);rev=p['task']['revision_context'];testpath=self.root/rid.split('/')[-1]/'test_native.py';th=c.sha(testpath.read_bytes())
        body={'format':e.FORMAT,'campaign_sha256':ch,'packet_sha256':ph,'repo':rid,'key_fingerprint':fp,'revision':rev,'created_at':'2020-01-01T00:00:00Z','environment_sha256':lh,'results':[{'request_id':native,'verdict':verdict,'note':'Fixture only','artifact_sha256':ah,'tests':[{'id':pol,'polarity':pol,'verdict':verdict,'path':'test_native.py','test_sha256':th,'log_sha256':lh} for pol in ('POSITIVE','NEGATIVE')]}],'artifacts':{'artifacts/'+h:h for h in (ah,lh)}}
        raw=a16.encoded(body);buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('response.json',raw);z.writestr('signature.ed25519',key.sign(raw));z.writestr('artifacts/'+ah,art);z.writestr('artifacts/'+lh,log)
        p=Path(self.f.tmp.name)/(rid.split('/')[-1]+'.zip');p.write_bytes(buf.getvalue());h=e.import_response(self.root,p)[0].stem;e.review(self.root,h,'ACCEPT','Synthetic fixture reviewed');return fp
    def test_real_identity(self):
        self.assertEqual(e.registered_git(self.root,self.f.p,None)[0]['identity'],'MATCH')
        self.git(self.f.p,'remote','set-url','origin','https://github.com/demo/other.git');self.assertEqual(e.registered_git(self.root,self.f.p,None)[0]['identity'],'MISMATCH')
    def test_missing_and_static_drift(self):
        a=g.assess(self.root);self.assertEqual(a['flows'][0]['state'],'MISSING_EVIDENCE');self.assertEqual(a['qualification'],'NOT_EVALUATED');self.assertEqual(a['contracts'][0]['state'],'STATIC_MATCH_ONLY');self.assertTrue(a['flows'][0]['context_sha256']);self.assertEqual(g.export(self.root,a).read_bytes(),a16.encoded(a));self.assertEqual(g.export(self.root,a).read_bytes(),a16.encoded(a))
        self.f.copy.write_bytes(b'drift');self.assertEqual(g.assess(self.root)['flows'][0]['state'],'STATIC_DRIFT')
    def test_two_context_bound_returns_never_qualify(self):
        a=g.assess(self.root);ctx=a['flows'][0]['context'];ch=self.make_campaign(a);self.make_return(ch,'demo/provider',ctx);self.assertEqual(g.assess(self.root,ch)['flows'][0]['state'],'REVIEW_REQUIRED')
        fp=self.make_return(ch,'demo/consumer',ctx);out=g.assess(self.root,ch);self.assertEqual(out['flows'][0]['state'],'READY_FOR_E2E');self.assertEqual(out['qualification'],'NOT_EVALUATED');self.assertEqual(g.digest(ctx),out['flows'][0]['context_sha256']);e.revoke(self.root,'demo/consumer',fp);self.assertNotEqual(g.assess(self.root,ch)['flows'][0]['state'],'READY_FOR_E2E')
    def test_unbound_and_dirty(self):
        a=g.assess(self.root);ctx=a['flows'][0]['context'];ch=self.make_campaign(a);self.make_return(ch,'demo/provider',ctx);self.make_return(ch,'demo/consumer',ctx,bound=False);self.assertEqual(g.assess(self.root,ch)['flows'][0]['state'],'REVIEW_REQUIRED');(self.f.q/'test_native.py').write_bytes(b'changed');self.assertEqual(g.assess(self.root,ch)['flows'][0]['state'],'BLOCKED')
    def test_projection_minimal_and_opt_in(self):
        a=g.assess(self.root);p=s.projection(self.root,a);raw=json.dumps(p);self.assertNotIn('context_sha256',raw);self.assertNotIn('schema.json',raw);self.assertNotIn('return_sha256',raw);self.assertNotIn(str(self.root),raw)
        with patch.object(s.bridge,'settings',return_value={'enabled':False,'audit_root':None}),patch.object(s.bridge,'send') as send:
            self.assertRaises(ValueError,s.transfer,self.root,a);send.assert_not_called()
        with patch.object(s.bridge,'settings',return_value={'enabled':True,'audit_root':'fixture'}),patch.object(s.bridge,'send',return_value={'state':'IMPORTED'}) as send:
            s.transfer(self.root,a);self.assertEqual(send.call_args.kwargs['command'],'qualification-import')
    def test_bound_failure_distinct_from_static_drift(self):
        a=g.assess(self.root);ch=self.make_campaign(a);self.make_return(ch,'demo/provider',a['flows'][0]['context'],verdict='FAIL');out=g.assess(self.root,ch);self.assertEqual(out['flows'][0]['state'],'OWNER_FAIL');self.assertEqual(out['contracts'][0]['state'],'STATIC_MATCH_ONLY');self.assertEqual(out['qualification'],'NOT_EVALUATED')
    def test_rejected_never_ready(self):
        f=dict(self.flow,review_status='REJECTED',required=None);(self.tool/b.FILENAME).write_bytes(a16.encoded({'schema':b.SCHEMA,'relations':[f]}));self.assertEqual(g.assess(self.root)['flows'][0]['state'],'NOT_REQUIRED')
