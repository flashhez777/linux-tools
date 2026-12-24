#!/usr/bin/env python3
"""Tests for GeForce NOW integration with the reversible FLASH CAKE scheduler."""
from pathlib import Path
import importlib.util
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("flash_geforcenow_kali", ROOT / "flash-geforcenow-kali.py")
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)


class FakeResponse:
    def __init__(self, value):
        self.value = value.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self.value if size < 0 else self.value[:size]


class IntegratedQosSchedulerTests(unittest.TestCase):
    def test_installs_owned_qos_installer_after_marker_verification(self):
        source = "#!/bin/bash\n# FLASH_QOS_SCHEDULER_INSTALLER_V1\necho ok\n"
        completed = type("R", (), {"returncode": 0, "stdout": "installed", "stderr": ""})()
        captured = []

        def fake_run(command, **_kwargs):
            captured.append(Path(command[-1]).read_text())
            return completed

        with patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None), \
             patch.object(app.urllib.request, "urlopen", return_value=FakeResponse(source)) as fetch, \
             patch.object(app.subprocess, "run", side_effect=fake_run) as run:
            message = app.run_qos_installer()

        fetch.assert_called_once_with(app.QOS_INSTALLER_URL, timeout=30)
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["/usr/bin/pkexec", "/bin/bash"])
        self.assertIn("FLASH_QOS_SCHEDULER_INSTALLER_V1", captured[0])
        self.assertIn("installed", message)

    def test_uninstaller_uses_its_own_identity_marker(self):
        source = "#!/bin/bash\n# FLASH_QOS_SCHEDULER_UNINSTALLER_V1\necho restored\n"
        completed = type("R", (), {"returncode": 0, "stdout": "restored qdisc", "stderr": ""})()
        captured = []

        def fake_run(command, **_kwargs):
            captured.append(Path(command[-1]).read_text())
            return completed

        with patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None), \
             patch.object(app.urllib.request, "urlopen", return_value=FakeResponse(source)) as fetch, \
             patch.object(app.subprocess, "run", side_effect=fake_run):
            message = app.run_qos_installer(uninstall=True)

        fetch.assert_called_once_with(app.QOS_UNINSTALLER_URL, timeout=30)
        self.assertIn("FLASH_QOS_SCHEDULER_UNINSTALLER_V1", captured[0])
        self.assertIn("restored qdisc", message)

    def test_refuses_untrusted_download_without_marker(self):
        with patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None), \
             patch.object(app.urllib.request, "urlopen", return_value=FakeResponse("#!/bin/bash\necho unknown\n")), \
             patch.object(app.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "identity marker"):
                app.run_qos_installer()
        run.assert_not_called()

    def test_requires_pkexec_or_interactive_sudo(self):
        with patch.object(app.shutil, "which", return_value=None), \
             patch.object(app.sys.stdin, "isatty", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "authorization"):
                app.run_qos_installer()

    def test_reports_privileged_installer_failure(self):
        source = "#!/bin/bash\n# FLASH_QOS_SCHEDULER_INSTALLER_V1\n"
        failed = type("R", (), {"returncode": 1, "stdout": "", "stderr": "CAKE unavailable"})()
        with patch.object(app.shutil, "which", side_effect=lambda name: "/usr/bin/pkexec" if name == "pkexec" else None), \
             patch.object(app.urllib.request, "urlopen", return_value=FakeResponse(source)), \
             patch.object(app.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "CAKE unavailable"):
                app.run_qos_installer()


if __name__ == "__main__":
    unittest.main()
