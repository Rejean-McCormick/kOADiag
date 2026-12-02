import unittest
from koa_ecosystem_diag.alignment_discovery import github_id, cfg_version, requirements, extra_manifest_rows
import json

class DiscoveryTest(unittest.TestCase):
    def test_exact_github_identity(self):
        for s in ['https://github.com/demo/Provider','git+https://github.com/demo/Provider.git@abc','github:demo/Provider#main','git+https://github.com/demo/Provider.git@abc#subdirectory=src']:
            self.assertEqual(github_id(s),'demo/provider')
        for s in ['https://github.com.evil/demo/Provider','https://user:secret@github.com/demo/Provider','https://github.com/demo/Provider?token=secret','https://github.com/demo/Provider/tree/main','../provider',None]:
            self.assertIsNone(github_id(s))
    def test_literal_setup_cfg(self):
        self.assertEqual(cfg_version(b'[metadata]\nname = demo\nversion = 1.2.3\n'),('demo','1.2.3'))
        self.assertEqual(cfg_version(b'[metadata]\nname = demo\nversion = attr: demo.__version__\n'),('demo',None))
    def test_requirements_and_context(self):
        rows,n=requirements('demo>=1,<2\nconditional; python_version < "3.12"\nother @ git+https://github.com/demo/provider.git@main\n-r secret.txt\n--index-url https://secret.invalid\n${TOKEN}\n# comment\n')
        self.assertEqual(n,3); self.assertEqual(rows[0],('demo','PEP440','<2,>=1',False,None)); self.assertTrue(rows[1][3]); self.assertEqual(rows[2][-1],'demo/provider'); self.assertTrue(requirements('demo==1',True)[0][0][3]); self.assertNotIn('secret',str(rows))
    def test_npm_links(self):
        raw=json.dumps({'dependencies':{'alias':'github:demo/provider#main'},'devDependencies':{'tool':'git+https://github.com/demo/tool.git'}}).encode()
        self.assertEqual(list(extra_manifest_rows(raw,'npm')),[('alias','dependencies','demo/provider',False),('tool','devDependencies','demo/tool',True)])
    def test_pep621_links(self):
        raw=b'[project]\nname="demo"\ndependencies=["alias @ git+https://github.com/demo/provider.git@main"]\n'
        self.assertEqual(list(extra_manifest_rows(raw,'pep621')),[('alias','dependencies','demo/provider',False)])
    def test_limit(self):
        rows,n=requirements('demo==1\n'*2001); self.assertFalse(rows); self.assertEqual(n,2001)
