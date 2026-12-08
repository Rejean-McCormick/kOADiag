import tkinter as tk
import unittest
import time
from unittest.mock import Mock
from koa_ecosystem_diag.tk_lifecycle import owned_after, cancel_owned_after

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        try:self.root=tk.Tk()
        except tk.TclError as exc:
            if 'display' in str(exc).lower():self.skipTest('Tk display unavailable')
            raise
        self.addCleanup(self.root.destroy)
        self.errors=[]
        self.root.tk.createcommand('bgerror',lambda msg:self.errors.append(msg))
    def pump(self):
        until=time.monotonic()+0.08
        while time.monotonic()<until:self.root.update();time.sleep(0.005)
    def test_destroy_cancels_and_child_destroy_does_not_cancel_parent(self):
        frame=tk.Frame(self.root);child=tk.Frame(frame);run=Mock();other=Mock()
        first=owned_after(frame,20,run);owned_after(child,20,other)
        child.destroy();self.pump();run.assert_called_once();other.assert_not_called()
        self.assertNotIn(first,frame._koa_owned_after['pending'])
        token=owned_after(frame,30,other);frame.destroy();self.pump()
        other.assert_not_called();self.assertNotIn(token,self.root.tk.call('after','info'));self.assertEqual(self.errors,[])
    def test_repeat_and_explicit_cancel(self):
        frame=tk.Frame(self.root);calls=[]
        def tick():calls.append(1);owned_after(frame,10,tick)
        owned_after(frame,10,tick);self.pump();self.assertGreater(len(calls),0)
        frame.destroy();n=len(calls);self.pump();self.assertEqual(len(calls),n);self.assertEqual(self.errors,[])
        frame=tk.Frame(self.root);run=Mock();token=owned_after(frame,10,run);cancel_owned_after(frame,token);self.pump();run.assert_not_called()
    def test_root_destroy_removes_root_owned_callbacks(self):
        # Toplevel destruction must not leave callbacks in a surviving interpreter.
        win=tk.Toplevel(self.root);run=Mock();token=owned_after(win,25,run);win.destroy();self.pump()
        self.assertNotIn(token,self.root.tk.call('after','info'));run.assert_not_called();self.assertEqual(self.errors,[])
