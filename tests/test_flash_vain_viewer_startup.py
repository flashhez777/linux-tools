#!/usr/bin/env python3
"""Regression tests for VAIN Viewer launch and privilege behavior."""
import contextlib
import io
import unittest
from unittest import mock
import flash_vain_viewer as core
import flash_vain_viewer_modern as modern

class FakeViewer:
    def __init__(self):
        self.busy=True
        self.snapshot={}
        self._automatic_privileged_probe_active=False
        self._auto_privileged_scan_pending=True
        self.after_calls=[]
    def set_status(self,value,_color=None): self.status=value
    def render(self): return None
    def after(self,delay,callback): self.after_calls.append((delay,callback))
    def _start_automatic_privileged_probe(self):
        raise AssertionError("startup must never request administrator access")

class StartupAndPrivilegeTests(unittest.TestCase):
    def test_first_scan_completion_never_schedules_a_privileged_action(self):
        app=FakeViewer()
        core.VainViewerApp._finish_worker(app,{"cpu":{"ready":True}},None)
        self.assertFalse(app.busy)
        self.assertTrue(app.snapshot["cpu"]["ready"])
        self.assertEqual(app.after_calls,[])

    def test_manual_deep_probe_is_the_only_root_inventory_entrypoint(self):
        import inspect
        signature=inspect.signature(core.VainViewerApp.deep_probe)
        self.assertEqual(list(signature.parameters),["self"])

    def test_modern_logo_padding_is_valid_for_tk_geometry_managers(self):
        source=open(modern.__file__,encoding="utf-8").read().replace(" ","")
        self.assertNotIn("pady=(1,-3)",source)

    def test_modern_main_reports_tk_initialization_errors_instead_of_traceback(self):
        fake_tk=type("FakeTk",(),{"TclError":RuntimeError})
        error=io.StringIO()
        with (
            mock.patch.object(modern,"tk",fake_tk),
            mock.patch.object(modern,"ttk",object()),
            mock.patch.object(modern,"ModernVainViewerApp",side_effect=RuntimeError("display unavailable")),
            contextlib.redirect_stderr(error),
        ):
            result=modern.main()
        self.assertEqual(result,3)
        self.assertIn("display unavailable",error.getvalue())

    def test_installer_installs_scoped_polkit_action_and_fixed_root_wrapper(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        installer=(root/"install-flash-vain-viewer.sh").read_text(encoding="utf-8")
        policy=root/"polkit"/"org.flash.vain-viewer.policy"
        wrapper=root/"scripts"/"flash-vain-viewer-root"
        self.assertIn("org.flash.vain-viewer.policy",installer)
        self.assertIn("flash-vain-viewer-root",installer)
        self.assertTrue(policy.is_file())
        self.assertTrue(wrapper.is_file())
        policy_text=policy.read_text(encoding="utf-8")
        self.assertIn("org.freedesktop.policykit.exec.path",policy_text)
        self.assertIn("/usr/libexec/flash-vain-viewer/root-helper",policy_text)

if __name__=="__main__":
    unittest.main()
