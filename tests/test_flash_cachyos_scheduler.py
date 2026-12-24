#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-cachyos-scheduler.py"
SPEC = importlib.util.spec_from_file_location("flash_cachyos_scheduler", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class CachyOSCatalogTests(unittest.TestCase):
    def test_scheduler_catalog_includes_cachyos_documented_schedulers(self):
        for name in ("bpfland", "lavd", "p2dq", "rusty", "beerland",
                     "cake", "flow", "forge", "pandemonium", "tickless"):
            with self.subTest(name=name):
                self.assertIn(name, MODULE.SCHEDULER_CATALOG)

    def test_profiles_include_documented_bpfland_lavd_and_p2dq_flags(self):
        self.assertEqual(MODULE.DOCUMENTED_ARGS["bpfland"]["lowlatency"],
                         ["-m", "performance"])
        self.assertEqual(MODULE.DOCUMENTED_ARGS["lavd"]["gaming"],
                         ["--performance", "--pinned-slice-us", "500"])
        self.assertEqual(MODULE.DOCUMENTED_ARGS["p2dq"]["powersave"],
                         ["--sched-mode", "efficiency"])

    def test_experimental_tickless_is_explicitly_marked(self):
        self.assertTrue(MODULE.SCHEDULER_CATALOG["tickless"]["experimental"])
        self.assertFalse(MODULE.SCHEDULER_CATALOG["lavd"]["experimental"])


class KernelCapabilityTests(unittest.TestCase):
    def test_detects_sched_ext_from_kernel_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "config"
            config.write_text("CONFIG_SCHED_CLASS_EXT=y\nCONFIG_SCHED_BORE=n\n", encoding="utf-8")
            status = MODULE.detect_kernel_capabilities(config_path=config, sysfs_root=Path(temporary) / "none")
        self.assertTrue(status["sched_ext"]["compiled"])
        self.assertFalse(status["bore"]["compiled"])

    def test_detects_bore_sysctls_only_when_present(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sched_bore").write_text("1\n", encoding="utf-8")
            (root / "sched_burst_inherit_type").write_text("2\n", encoding="utf-8")
            status = MODULE.read_bore_status(root)
        self.assertTrue(status["available"])
        self.assertEqual(status["values"]["sched_bore"], 1)
        self.assertNotIn("sched_burst_penalty_scale", status["values"])

    def test_bore_defaults_use_cachyos_upstream_values(self):
        self.assertEqual(MODULE.BORE_DEFAULTS["sched_bore"], 1)
        self.assertEqual(MODULE.BORE_DEFAULTS["sched_burst_inherit_type"], 2)
        self.assertEqual(MODULE.BORE_DEFAULTS["sched_burst_penalty_scale"], 1536)
        self.assertEqual(MODULE.BORE_DEFAULTS["sched_credit_cap_us"], 16000)

    def test_bore_values_are_range_checked(self):
        MODULE.validate_bore_value("sched_bore", 1)
        MODULE.validate_bore_value("sched_burst_penalty_scale", 4095)
        with self.assertRaises(ValueError):
            MODULE.validate_bore_value("sched_bore", 2)
        with self.assertRaises(ValueError):
            MODULE.validate_bore_value("sched_burst_penalty_scale", 4096)


class SchedExtControlTests(unittest.TestCase):
    def test_parses_scheduler_names_with_or_without_scx_prefix(self):
        found = MODULE.parse_scx_scheduler_list("bpfland\nlavd\nscx_rusty\n")
        self.assertEqual(found, {"bpfland", "lavd", "rusty"})

    def test_parses_configured_modes(self):
        modes = MODULE.parse_scx_modes("auto\ngaming\nlowlatency\npowersave\nserver\n")
        self.assertEqual(modes, {"auto", "gaming", "lowlatency", "powersave", "server"})

    def test_loader_config_update_preserves_other_sections(self):
        original = 'default_sched = "scx_bpfland"\ndefault_mode = "Auto"\n\n[scheds.scx_lavd]\nauto_mode = ["--performance"]\n'
        updated = MODULE.update_loader_config(original, "scx_lavd", "Gaming")
        self.assertIn('default_sched = "scx_lavd"', updated)
        self.assertIn('default_mode = "Gaming"', updated)
        self.assertIn('auto_mode = ["--performance"]', updated)

    def test_loader_config_update_inserts_missing_defaults_before_tables(self):
        original = '[scheds.scx_bpfland]\nauto_mode = []\n'
        updated = MODULE.update_loader_config(original, "scx_bpfland", "Auto")
        self.assertTrue(updated.startswith('default_sched = "scx_bpfland"\ndefault_mode = "Auto"'))

    def test_documented_arguments_are_serialized_for_scxctl(self):
        self.assertEqual(MODULE.scxctl_args_value(["-m", "performance", "-w"]),
                         "-m,performance,-w")

    def test_scheduler_switch_refuses_missing_sched_ext_support(self):
        with patch.object(MODULE, "detect_kernel_capabilities", return_value={
            "sched_ext": {"compiled": False, "active": False, "state": "unsupported"},
            "bore": {"compiled": False, "available": False},
        }):
            with self.assertRaises(RuntimeError):
                MODULE.require_sched_ext_support()

    def test_service_manager_conflict_is_detected(self):
        with patch.object(MODULE, "systemd_unit_active", side_effect=lambda unit: unit == "scx.service"):
            with self.assertRaises(RuntimeError):
                MODULE.ensure_loader_exclusive()


class BoreRestoreTests(unittest.TestCase):
    def test_bore_restore_only_reverts_values_still_owned_by_flash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sysctl"
            root.mkdir()
            (root / "sched_bore").write_text("0\n", encoding="utf-8")
            state = Path(temporary) / "state.json"
            MODULE.apply_bore_values({"sched_bore": 1}, sysctl_root=root, state_file=state)
            (root / "sched_bore").write_text("0\n", encoding="utf-8")
            result = MODULE.restore_bore_values(sysctl_root=root, state_file=state)
        self.assertEqual(result["conflicts"], 1)
        self.assertEqual(result["restored"], 0)

    def test_bore_restore_recovers_original_value(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sysctl"
            root.mkdir()
            (root / "sched_bore").write_text("0\n", encoding="utf-8")
            state = Path(temporary) / "state.json"
            MODULE.apply_bore_values({"sched_bore": 1}, sysctl_root=root, state_file=state)
            result = MODULE.restore_bore_values(sysctl_root=root, state_file=state)
            current = (root / "sched_bore").read_text(encoding="utf-8").strip()
        self.assertEqual(result["restored"], 1)
        self.assertEqual(current, "0")


    def test_scxctl_command_uses_documented_start_and_switch_modes(self):
        start = MODULE.build_scxctl_switch_command(
            "/usr/bin/scxctl", "lavd", "gaming", set(MODULE.SCX_MODES), action="start"
        )
        switch = MODULE.build_scxctl_switch_command(
            "/usr/bin/scxctl", "scx_bpfland", "lowlatency", set(MODULE.SCX_MODES), action="switch"
        )
        self.assertEqual(start, [
            "/usr/bin/scxctl", "start", "--sched", "scx_lavd", "--mode", "gaming"
        ])
        self.assertEqual(switch, [
            "/usr/bin/scxctl", "switch", "--sched", "scx_bpfland", "--mode", "lowlatency"
        ])

    def test_scx_loader_mode_arrays_are_parsed_from_scheduler_section(self):
        config = """default_sched = "scx_lavd"
default_mode = "Gaming"

[scheds.scx_lavd]
auto_mode = ["--autopilot", "--pinned-slice-us", "500"]
gaming_mode = ["--performance", "--pinned-slice-us", "500"]

[scheds.scx_bpfland]
lowlatency_mode = ["-m", "performance"]
"""
        modes = MODULE.parse_loader_config_modes(config, "lavd")
        self.assertEqual(modes["auto"], ["--autopilot", "--pinned-slice-us", "500"])
        self.assertEqual(modes["gaming"], ["--performance", "--pinned-slice-us", "500"])
        self.assertNotIn("lowlatency", modes)

    def test_tickless_is_not_selected_by_default_auto_catalog_order(self):
        stable = [
            name for name, metadata in MODULE.SCHEDULER_CATALOG.items()
            if not metadata["experimental"]
        ]
        self.assertNotIn("tickless", stable)

    def test_loader_default_parser_preserves_existing_user_choice(self):
        defaults = MODULE.parse_loader_defaults(
            'default_sched = "scx_lavd"\ndefault_mode = "Gaming"\n[scheds.scx_lavd]\n'
        )
        self.assertEqual(defaults, {"default_sched": "scx_lavd", "default_mode": "Gaming"})

    def test_auto_profile_prefers_existing_installed_scheduler(self):
        selected = MODULE.choose_auto_scheduler(
            {"default_sched": "scx_lavd", "default_mode": "Gaming"},
            {"lavd", "bpfland"},
        )
        self.assertEqual(selected, ("lavd", "gaming"))



if __name__ == "__main__":
    unittest.main()
