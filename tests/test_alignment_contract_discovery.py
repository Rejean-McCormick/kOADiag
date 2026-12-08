import json, os, unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import test_alignment_contract_catalog as fixture
from koa_ecosystem_diag import contract_discovery as d,contract_catalog as c,contract_discovery_sync as sync,contract_sync as a11,alignment_sync as bridge
from koa_ecosystem_diag.alignment_qualification import private_base

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.CatalogTest();self.f.setUp();self.addCleanup(self.f.doCleanups);self.root=self.f.root;self.repo=self.f.p;self.rid='demo/provider'
    def new(self, path='contracts/extra.schema.json',raw=b'{"version":"1.2.3","type":"object"}'):
        p=self.repo/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);return p
    def owner(self,rows,path='contracts/contract-catalog.v1.json'):
        return self.new(path,json.dumps({'format':'koa.owner-contract-catalog.v1','owner':self.rid,'classification':'OBSERVED_SNAPSHOT_CANDIDATE','contracts':rows}).encode())
    def row(self,path='contracts/extra.schema.json',id='demo.schema:extra'):
        return {'id':id,'owner':self.rid,'family':'DOMAIN_SEMANTIC','version':'1.2.3','state':'OBSERVED','files':[{'repo':self.rid,'path':path,'sha256':c.sha((self.repo/path).read_bytes())}],'copies':[],'declared_sources':['consumer'],'declared_targets':['provider']}
    def test_candidate_is_not_owner_or_qualification(self):
        self.new();self.new('contracts/openapi.yaml',b'openapi: 3.0.0\n');self.new('legacy/old.schema.json');self.new('contracts/secret.txt',b'private')
        obs,doc=d.collect(self.root);paths={r['path']:r for r in obs['candidates']};self.assertIn('contracts/extra.schema.json',paths);self.assertEqual(paths['contracts/extra.schema.json']['version'],'1.2.3');self.assertIn('contracts/openapi.yaml',paths);self.assertIsNone(paths['contracts/openapi.yaml']['version']);self.assertNotIn('legacy/old.schema.json',paths);self.assertEqual(len(paths),2);self.assertEqual(doc['proposed_updates'],[]);self.assertEqual(obs['qualification'],'NOT_EVALUATED');self.assertNotIn('private',json.dumps(obs));self.assertNotIn(str(self.root),json.dumps(doc))
    def test_owner_offer_and_private_candidate(self):
        self.new();r=self.row();self.owner([r,self.f.cat['contracts'][0]]);obs,doc=d.collect(self.root);self.assertEqual([o['status'] for o in obs['offers']],['NEW_REVIEW','UNCHANGED']);old=(self.f.reg/'contract-registry.v1.json').read_bytes();p=d.prepare_candidate(self.root,doc,[r['id']]);self.assertEqual(len(p['registry']['contracts']),2);self.assertEqual(p['qualification'],'NOT_EVALUATED');self.assertEqual((self.f.reg/'contract-registry.v1.json').read_bytes(),old);self.new(raw=b'changed');self.assertRaises(ValueError,d.prepare_candidate,self.root,doc,[r['id']]);self.assertEqual(d.collect(self.root)[0]['offers'][0]['status'],'BYTES_UNVERIFIED')
    def test_invalid_and_conflict(self):
        self.new();r=self.row();r['files'][0]['path']='../escape';self.owner([r]);self.assertEqual(d.collect(self.root)[0]['offers'][0]['status'],'INVALID_EXPORT');r=self.row('schema.json');self.owner([r]);self.assertEqual(d.collect(self.root)[0]['offers'][0]['status'],'CONFLICT')
    def test_removed_not_deleted(self):
        self.new();self.owner([self.row()]);obs,doc=d.collect(self.root);self.assertIn('REMOVAL_REVIEW',[r['status'] for r in obs['offers']]);self.assertEqual(len(doc['proposed_updates']),1);self.assertEqual(len(d.prepare_candidate(self.root,doc,['demo.schema:extra'])['registry']['contracts']),2)
    def test_direction_not_dependency_and_drift(self):
        obs,_=d.collect(self.root);roles={(r['role'],r['repo']) for r in obs['matrix']};self.assertIn(('SOURCE','demo/consumer'),roles);self.assertIn(('TARGET','demo/provider'),roles);self.assertIn(('COPY','demo/consumer'),roles);self.assertEqual({r['status'] for r in obs['matrix']},{'STATIC_MATCH_ONLY'});self.f.file.write_bytes(b'changed');self.assertEqual({r['status'] for r in d.collect(self.root)[0]['matrix']},{'REVIEW_REQUIRED'})
    def test_bounds_and_nested(self):
        self.new('contracts/one.schema.json');self.new('contracts/two.schema.json');self.new('nested/.git');self.new('nested/nested.schema.json')
        with patch.object(d,'MAX_CANDIDATES',1):obs,_=d.collect(self.root);r=next(x for x in obs['repositories'] if x['repo']==self.rid);self.assertEqual(r['candidates'],1);self.assertIn('CANDIDATE_LIMIT',r['gaps'])
        obs,_=d.collect(self.root);self.assertNotIn('nested/nested.schema.json',[x['path'] for x in obs['candidates']])
    def test_cross_catalog_copy_unverified(self):
        self.new();r=self.row();r['copies']=[{'repo':'demo/consumer','path':'extra.schema.json','sha256':r['files'][0]['sha256'],'of_path':r['files'][0]['path'],'pin_manifest':'SHA256SUMS.json'}];self.owner([r]);self.assertEqual(d.collect(self.root)[0]['offers'][0]['status'],'BYTES_UNVERIFIED')
    def test_consent_and_retry(self):
        run='20261202T120000Z-abcdef123456';audit=Path(self.f.tmp.name)/'audit';audit.mkdir();cfg={'enabled':True,'audit_root':str(audit)}
        with patch.object(bridge,'settings',return_value=cfg),patch.object(bridge,'check_importer'):
            self.assertFalse(sync.authorized(self.root));self.assertRaises(ValueError,sync.configure,self.root,True);a11.configure(self.root,True);self.assertFalse(sync.authorized(self.root));sync.configure(self.root,True)
            data,doc=d.collect(self.root);data['linked_inventory_run']=run
            with patch.object(sync,'latest_inventory',return_value=run),patch.object(sync,'collect',return_value=(data,doc)) as collect,patch.object(bridge,'send',side_effect=ValueError('FAIL')):self.assertEqual(sync.sync(self.root)['errors'],1);self.assertEqual(collect.call_count,1)
            with patch.object(sync,'latest_inventory',return_value=run),patch.object(sync,'collect') as collect,patch.object(bridge,'send',return_value={'sha256':bridge.sha(bridge.canonical(data)),'state':'IMPORTED','run_id':data['run_id']}) as send:self.assertEqual(sync.sync(self.root)['sent'],1);collect.assert_not_called();self.assertEqual(send.call_args.kwargs['command'],'discovery-import');self.assertNotIn('native_evidence_requests',send.call_args.args[2])
            a11.configure(self.root,False);self.assertFalse(sync.authorized(self.root))
    def test_core_authority_claim_without_policy_refused(self):
        self.new();r=self.row();r['family']='INTERNAL_INTERACTION';self.owner([r]);obs,doc=d.collect(self.root);self.assertEqual(obs['offers'][0]['status'],'AUTHORITY_REVIEW');self.assertEqual(doc['proposed_updates'],[])
    def test_history_logical_and_exact_and_rejected(self):
        flow={'boundary_key':'a'*20,'source':'demo/provider','target':None,'review':'DEFERRED','required':None,'source_sha256':'b'*64}
        labels={'a'*20:('provider','uckk','publication/1.0')};mapping={'provider':'demo/provider'};logical={'uckk'};pairs={('demo/provider','@uckk'):{'ik.profile:publication/1.0','ik.profile:other/2'}}
        result=d.reconcile_history([flow],labels,mapping,logical,pairs)[0];self.assertEqual(result['target_kind'],'LOGICAL_PARTICIPANT');self.assertIsNone(result['target_candidate']);self.assertEqual(result['profile_candidates'],['ik.profile:publication/1.0']);self.assertEqual(result['match_kind'],'EXACT_PROFILE_AND_ENDPOINTS');self.assertEqual(result['review'],'DEFERRED')
        flow['review']='REJECTED';self.assertEqual(d.reconcile_history([flow],labels,mapping,logical,pairs)[0]['profile_candidates'],[])
    def test_mandate_requires_native_evidence(self):
        _,doc=d.collect(self.root);m=d.mandate_markdown(doc,'demo/provider');self.assertIn('NATIVE_PROOF_REQUEST',m);self.assertIn('NOT_EVALUATED',m);self.assertNotIn(str(self.root),m)
    def test_owner_export_omission_preserves_c0_consumer_copies(self):
        r=deepcopy(self.f.cat['contracts'][0]);r['copies']=[];self.owner([r]);obs,doc=d.collect(self.root);self.assertEqual(obs['offers'][0]['status'],'UNCHANGED');self.assertEqual(doc['proposed_updates'],[]);self.assertIn(('COPY','demo/consumer'),[(r['role'],r['repo']) for r in obs['matrix']])
