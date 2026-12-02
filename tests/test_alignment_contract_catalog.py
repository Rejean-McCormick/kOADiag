import hashlib,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from koa_ecosystem_diag import contract_catalog as c, contract_sync as sync, alignment_sync as bridge
from koa_ecosystem_diag.alignment_trusted_code import verified_bytes
from koa_ecosystem_diag.version_inventory import REGISTRY
from koa_ecosystem_diag.alignment_qualification import private_base

class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'root';self.root.mkdir();self.env=patch.dict(os.environ,{'LOCALAPPDATA':str(Path(self.tmp.name)/'private')});self.env.start();self.addCleanup(self.env.stop)
        self.reg=self.root/REGISTRY;self.reg.mkdir(parents=True);self.p=self.root/'provider';self.q=self.root/'consumer';self.p.mkdir();self.q.mkdir();self.raw=b'{"a":1}\n';self.pin=hashlib.sha256(self.raw).hexdigest();self.file=self.p/'schema.json';self.file.write_bytes(self.raw);self.copy=self.q/'schema.json';self.copy.write_bytes(self.raw);self.manifest=self.q/'SHA256SUMS.json';self.manifest.write_text(json.dumps({'algorithm':'sha256','files':{'schema.json':self.pin}}));self.ids={'demo/provider','demo/consumer'}
        (self.reg/'repositories.json').write_text(json.dumps([{'github_repo':'demo/provider','local_root':r'C:\mycode\provider'},{'github_repo':'demo/consumer','local_root':r'C:\mycode\consumer'}]));(self.reg/'companion-tools.v1.json').write_text(json.dumps({'format':'koa.ecosystem.companion-tools.v1','repositories':[]}))
        self.cat={'format':c.FORMAT,'classification':'OBSERVED_SNAPSHOT_CANDIDATE','coverage':'PARTIAL','qualification':'NOT_EVALUATED','contracts':[{'id':'ik.profile:fixture/1.0','owner':'demo/provider','family':'INTERNAL_INTERACTION','version':'1.0','state':'INDEXED','files':[{'repo':'demo/provider','path':'schema.json','sha256':self.pin}],'declared_sources':['consumer'],'declared_targets':['provider'],'copies':[{'repo':'demo/consumer','path':'schema.json','sha256':self.pin,'of_path':'schema.json','pin_manifest':'SHA256SUMS.json'}]}],'owner_catalogs':[],'references':[]};self.save()
    def save(self): (self.reg/'contract-registry.v1.json').write_text(json.dumps(self.cat))
    def test_match_not_qualification(self):
        d=c.observe(self.root); self.assertEqual(c.summary(d)['copies'],{'COPY_MATCHES_OWNER':1});self.assertEqual(d['qualification'],'NOT_EVALUATED');self.assertEqual(c.review_dossier(d),[]);self.assertNotIn(str(self.root),json.dumps(d))
    def test_owner_drift(self):
        self.file.write_bytes(b'changed');d=c.observe(self.root);self.assertEqual(c.summary(d)['files'],{'BYTES_CHANGED':1});self.assertEqual(c.summary(d)['copies'],{'PIN_DIFFERS':1});self.assertEqual(len(c.review_dossier(d)),1)
    def test_pin_and_missing(self):
        self.manifest.unlink();self.assertEqual(c.summary(c.observe(self.root))['copies'],{'UNAVAILABLE':1});self.copy.unlink();self.assertEqual(c.summary(c.observe(self.root))['copies'],{'UNAVAILABLE':1})
    def test_no_normalizing_contract_bytes(self):
        self.copy.write_bytes(self.raw.replace(b'\n',b'\r\n'));self.assertEqual(c.summary(c.observe(self.root))['copies'],{'PIN_DIFFERS':1})
    def test_duplicate_and_traversal(self):
        for path in ('../schema.json','a/../schema.json','a//b','x:secret','CON','a\\b'):
            x=deepcopy(self.cat);x['contracts'][0]['files'][0]['path']=path
            with self.assertRaises(ValueError):c.validate_catalog(x,self.ids)
        x=deepcopy(self.cat);x['contracts'].append(x['contracts'][0]);self.assertRaises(ValueError,c.validate_catalog,x,self.ids)
    def test_code_only_crlf(self):
        raw=b'print(1)\n';h=c.sha(raw);self.assertEqual(verified_bytes(raw.replace(b'\n',b'\r\n'),h),raw);self.assertRaises(ValueError,verified_bytes,b'print(2)\r\n',h)
    def test_separate_consent_and_queue(self):
        run='20261201T120000Z-abcdef123456'; audit=Path(self.tmp.name)/'audit'; audit.mkdir()
        with patch.object(bridge,'settings',return_value={'enabled':True,'audit_root':str(audit)}),patch.object(bridge,'check_importer'):
            self.assertFalse(sync.authorized(self.root));sync.configure(self.root,True);self.assertTrue(sync.authorized(self.root))
            d=c.observe(self.root);d['linked_inventory_run']=run
            with patch.object(sync,'latest_inventory',return_value=run),patch.object(sync,'observe',return_value=d) as collect,patch.object(bridge,'send',side_effect=ValueError('FAILED')):
                self.assertEqual(sync.sync(self.root)['errors'],1);self.assertEqual(collect.call_count,1)
            with patch.object(sync,'latest_inventory',return_value=run),patch.object(sync,'observe') as collect,patch.object(bridge,'send',return_value={'sha256':bridge.sha(bridge.canonical(d)),'state':'IMPORTED','run_id':d['run_id']}) as send:
                self.assertEqual(sync.sync(self.root)['sent'],1);collect.assert_not_called();self.assertEqual(send.call_args.kwargs['command'],'contracts-import')
            sync.configure(self.root,False);self.assertFalse(sync.authorized(self.root))
