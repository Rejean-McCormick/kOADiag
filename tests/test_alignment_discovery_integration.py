import unittest
import test_alignment_analysis as fixtures
from koa_ecosystem_diag.alignment_qualification import review_catalog

class DiscoveryIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.AnalysisTest(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
    def test_root_requirements_setup_cfg(self):
        p=self.f.repo('provider'); c=self.f.repo('consumer'); (p/'setup.cfg').write_text('[metadata]\nname = provider-py\nversion = 1.2.3\n'); (c/'requirements.txt').write_text('provider-py>=1,<2\n-r unsupported.txt\n'); i,d,a=self.f.scan(); e=a[0]['edges']; self.assertEqual(len(e),1); self.assertEqual(e[0]['review'],'UNREVIEWED'); self.assertEqual(e[0]['consumer'],'demo/consumer'); self.assertEqual(e[0]['provider'],'demo/provider::setup.cfg#setup-cfg'); self.assertEqual(a[1]['results'][0]['status'],'UNKNOWN'); self.assertTrue(any(g['code']=='UNSUPPORTED_REQUIREMENT_LINES' for g in a[2]['gaps'])); catalog=review_catalog((i,d),a); self.assertTrue(catalog['proposals'][0]['decision_required']); self.assertEqual(catalog['qualification'],'NOT_EVALUATED')
    def test_url_identity_over_alias(self):
        p=self.f.repo('provider'); self.f.repo('alias'); c=self.f.repo('consumer',deps={'alias':'github:demo/provider#main'}); _,_,a=self.f.scan(); self.assertEqual(len(a[0]['edges']),1); self.assertEqual(a[0]['edges'][0]['provider'],'demo/provider'); self.assertEqual(a[0]['edges'][0]['review'],'UNREVIEWED')
    def test_version_txt(self):
        p=self.f.repo('a'); (p/'VERSION.txt').write_text('2.0.0\n'); i,_,_=self.f.scan(); repo=next(c for c in i['components'] if c['component_kind']=='repository'); self.assertEqual(repo['positions']['local']['version'],'2.0.0')
