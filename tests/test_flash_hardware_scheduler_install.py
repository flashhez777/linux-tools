import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HardwareSchedulerInstallTests(unittest.TestCase):
    def test_installer_uses_tls_checks_marker_and_compiles(self):
        text = (ROOT / "install-flash-hardware-scheduler.sh").read_text()
        self.assertIn("--proto '=https' --tlsv1.2", text)
        self.assertIn("py_compile", text)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_V1", text)
        self.assertIn("flash-hardware-scheduler-dwm.service", text)

    def test_uninstaller_restores_irq_before_removing_binary(self):
        text = (ROOT / "uninstall-flash-hardware-scheduler.sh").read_text()
        self.assertLess(text.index("interrupts restore"), text.index("rm --"))
        self.assertIn("FLASH_HARDWARE_SCHEDULER_V1", text)

    def test_dwm_unit_is_user_scoped_and_unprivileged(self):
        text = (ROOT / "systemd/user/flash-hardware-scheduler-dwm.service").read_text()
        self.assertIn("FLASH_HARDWARE_SCHEDULER_DWM_V1", text)
        self.assertIn("dwm-watch", text)
        self.assertIn("NoNewPrivileges=yes", text)

    def test_docs_distinguish_linux_idle_and_runtime_managed_npus(self):
        text = (ROOT / "docs/FLASH-HARDWARE-SCHEDULER.md").read_text()
        self.assertIn("per-CPU idle task", text)
        self.assertIn("vendor driver/runtime owns", text)
        self.assertIn("irqbalance", text)


if __name__ == "__main__":
    unittest.main()
