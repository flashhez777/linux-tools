#!/usr/bin/env python3
"""Regression tests for VAIN Viewer launch and privilege behavior."""
import contextlib
import io
import unittest
from unittest import mock
from pathlib import Path
import flash_vain_viewer as core
import flash_vain_viewer_modern as modern

class StartupAndPrivilegeTests(unittest.TestCase):
    def test_worker_results_are_delivered_by_the_main_thread_queue(self):
        source=Path(core.__file__).read_text(encoding="utf-8")
        self.assertIn("self._worker_results.put((result, error))",source)
        self.assertNotIn("self.after(0, lambda: self._finish_worker",source)
        self.assertIn("def _drain_worker_results(self)",source)

    def test_initial_scan_does_not_schedule_a_privileged_action(self):
        source=Path(core.__file__).read_text(encoding="utf-8")
        self.assertNotIn("_start_automatic_privileged_probe",source)
        self.assertNotIn("deep_probe(automatic=True)",source)
        self.assertNotIn("_auto_privileged_scan_pending",source)
        self.assertIn("def deep_probe(self) -> None",source)

    def test_manual_deep_probe_has_no_automatic_bypass_parameter(self):
        source=Path(core.__file__).read_text(encoding="utf-8")
        self.assertIn("def deep_probe(self) -> None",source)
        self.assertNotIn("automatic: bool = False",source)

    def test_modern_logo_padding_is_valid_for_tk_geometry_managers(self):
        source=open(modern.__file__,encoding="utf-8").read().replace(" ","")
        self.assertNotIn("pady=(1,-3)",source)

    def test_modern_main_reports_tk_initialization_errors_instead_of_traceback(self):
        fake_tk=type("FakeTk",(),{"TclError":RuntimeError})
        error=io.StringIO()
        with (
            mock.patch.object(modern,"tk",fake_tk),
            mock.patch.object(modern,"ttk",object()),
            mock.patch.object(modern.core,"VainViewerApp",object,create=True),
            mock.patch.object(modern,"ModernVainViewerApp",side_effect=RuntimeError("display unavailable"),create=True),
            contextlib.redirect_stderr(error),
        ):
            result=modern.main()
        self.assertEqual(result,3)
        self.assertIn("display unavailable",error.getvalue())


    def test_privileged_action_uses_fixed_wrapper_instead_of_python_interpreter(self):
        import subprocess
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temporary:
            wrapper=Path(temporary)/"root-helper"
            wrapper.write_text("#!/bin/sh\nexit 0\n",encoding="utf-8")
            wrapper.chmod(0o755)
            completed=subprocess.CompletedProcess([],0,'{"success": true}',"")
            with (
                mock.patch.object(core,"PRIV_HELPER_WRAPPER",wrapper),
                mock.patch.object(core.os,"geteuid",return_value=1000),
                mock.patch.object(core.shutil,"which",return_value="/usr/bin/pkexec"),
                mock.patch.object(core.subprocess,"run",return_value=completed) as run,
            ):
                result=core.run_privileged_action("inventory")
        self.assertTrue(result["success"])
        self.assertEqual(run.call_args.args[0],["/usr/bin/pkexec",str(wrapper),"inventory"])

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
