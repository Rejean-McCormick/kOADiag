"""Regression for the explicit retired lifecycle in the C0 registry."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from koa_ecosystem_diag.ik_diag_core import inventory

class LifecycleTests(unittest.TestCase):
    def test_retired_history_is_not_an_active_obligation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            rows=[
                {'github_repo':'demo/old','local_root':'C:\\mycode\\archive','lifecycle':'retired'},
                {'github_repo':'demo/active','local_root':'C:\\mycode\\missing','lifecycle':'active'},
                {'github_repo':'demo/legacy','local_root':'C:\\mycode\\legacy'},
                {'github_repo':'demo/unknown','local_root':'C:\\mycode\\unknown','lifecycle':'unknown'},
            ]
            result=inventory(rows,root)
            self.assertEqual(set(result),{'active','legacy','unknown'})
            self.assertFalse(result['active']['path'].exists())
            self.assertEqual(result['active']['path'],root.resolve()/'missing')
            self.assertEqual(len(rows),4)
    def test_retired_path_not_resolved(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(inventory([{'github_repo':'demo/old','local_root':'invalid retired history','lifecycle':'retired'}],Path(tmp)),{})
    def test_invalid_active_path_still_rejected(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                inventory([{'github_repo':'demo/live','local_root':'invalid active path'}],Path(tmp))

if __name__=='__main__':unittest.main()
