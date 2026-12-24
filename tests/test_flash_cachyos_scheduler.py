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

    def test_catalog_matches_scx_loader_builtin_scheduler_names(self):
        expected = {
            "beerland", "bpfland", "cake", "cosmos", "eevdf", "flash",
            "flow", "forge", "lavd", "mlfq", "p2dq", "pandemonium",
            "rburst", "reevdf", "rlocal", "rvtime", "rusty", "tickless",
        }
        self.assertEqual(set(MODULE.SCHEDULER_CATALOG), expected)

    def test_profiles_include_documented_bpfland_lavd_and_p2dq_flags(self):
        self.assertEqual(MODULE.DOCUMENTED_ARGS["bpfland"]["lowlatency"],
                         ["-m", "performance", "-w"])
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
            (root / "sched_burst_smoothness").write_text("0\n", encoding="utf-8")
            state = Path(temporary) / "state.json"
            MODULE.apply_bore_values({"sched_burst_smoothness": 2}, sysctl_root=root, state_file=state)
            (root / "sched_burst_smoothness").write_text("1\n", encoding="utf-8")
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
            "/usr/bin/scxctl", "start", "--sched", "lavd", "--mode", "gaming"
        ])
        self.assertEqual(switch, [
            "/usr/bin/scxctl", "switch", "--sched", "bpfland", "--mode", "lowlatency"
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




    def test_sched_ext_requires_both_compiled_config_and_runtime_sysfs(self):
        with self.assertRaises(RuntimeError):
            MODULE.require_sched_ext_support({
                "sched_ext": {
                    "compiled": True,
                    "sysfs_present": False,
                    "active": False,
                    "state": "unknown",
                }
            })

    def test_tickless_requires_nohz_full_without_editing_kernel_command_line(self):
        with tempfile.TemporaryDirectory() as temporary:
            cmdline = Path(temporary) / "cmdline"
            cmdline.write_text("quiet splash", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                MODULE.require_tickless_prerequisites(cmdline)
            cmdline.write_text("quiet nohz_full=4-7 rcu_nocbs=4-7", encoding="utf-8")
            MODULE.require_tickless_prerequisites(cmdline)

    def test_auto_selection_does_not_replace_unknown_custom_scheduler(self):
        selected = MODULE.choose_auto_scheduler(
            {"default_sched": "scx_custom_scheduler", "default_mode": "Gaming"},
            {"custom_scheduler", "lavd"},
        )
        self.assertIsNone(selected)

    def test_auto_selection_preserves_invalid_custom_mode_as_skip_candidate(self):
        with self.assertRaises(ValueError):
            MODULE.choose_auto_scheduler(
                {"default_sched": "scx_lavd", "default_mode": "Balanced"},
                {"lavd", "bpfland"},
            )

    def test_auto_configure_skips_sched_ext_when_kernel_does_not_support_it(self):
        with patch.object(MODULE.os, "geteuid", return_value=0), patch.object(
            MODULE, "detect_kernel_capabilities", return_value={
                "sched_ext": {"compiled": False, "sysfs_present": False, "active": False},
                "bore": {"compiled": False, "available": False},
            }
        ):
            result = MODULE.auto_configure()
        self.assertEqual(result["sched_ext"]["status"], "skipped")
        self.assertEqual(result["bore"]["status"], "not-available")


class BoreBootIdempotencyTests(unittest.TestCase):
    def test_reapply_after_kernel_resets_sysctl_to_saved_original(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sysctl"
            root.mkdir()
            path = root / "sched_bore"
            path.write_text("0\n", encoding="utf-8")
            state = Path(temporary) / "state.json"
            MODULE.apply_bore_values({"sched_bore": 1}, sysctl_root=root, state_file=state)
            path.write_text("0\n", encoding="utf-8")  # emulate the next kernel boot
            result = MODULE.apply_bore_values({"sched_bore": 1}, sysctl_root=root, state_file=state)
            current = path.read_text(encoding="utf-8").strip()
        self.assertEqual(result["applied"], ["sched_bore"])
        self.assertEqual(current, "1")

    def test_restore_after_kernel_reset_treats_original_as_already_restored(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sysctl"
            root.mkdir()
            path = root / "sched_bore"
            path.write_text("0\n", encoding="utf-8")
            state = Path(temporary) / "state.json"
            MODULE.apply_bore_values({"sched_bore": 1}, sysctl_root=root, state_file=state)
            path.write_text("0\n", encoding="utf-8")  # emulate reboot before uninstall
            result = MODULE.restore_bore_values(sysctl_root=root, state_file=state)
            current = path.read_text(encoding="utf-8").strip()
            state_exists = state.exists()
        self.assertEqual(result["already_original"], 1)
        self.assertEqual(result["conflicts"], 0)
        self.assertEqual(current, "0")
        self.assertFalse(state_exists)



class LoaderConfigSearchTests(unittest.TestCase):
    def test_scx_loader_search_order_includes_vendor_templates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            user_preferred = root / "etc/scx_loader/config.toml"
            user_legacy = root / "etc/scx_loader.toml"
            vendor_preferred = root / "usr/share/scx_loader/config.toml"
            vendor_legacy = root / "usr/share/scx_loader.toml"
            vendor_preferred.parent.mkdir(parents=True)
            vendor_legacy.parent.mkdir(parents=True, exist_ok=True)
            vendor_preferred.write_text(
                """default_sched = "scx_cosmos"
default_mode = "Auto"
""",
                encoding="utf-8",
            )
            vendor_legacy.write_text('default_sched = "scx_lavd"\n', encoding="utf-8")
            user_legacy.parent.mkdir(parents=True, exist_ok=True)
            paths = (user_preferred, user_legacy, vendor_preferred, vendor_legacy)
            with patch.object(MODULE, "LOADER_USER_CONFIG_CANDIDATES", (user_preferred, user_legacy)), \
                 patch.object(MODULE, "LOADER_VENDOR_CONFIG_CANDIDATES", (vendor_preferred, vendor_legacy)), \
                 patch.object(MODULE, "LOADER_CONFIG_CANDIDATES", paths):
                self.assertEqual(MODULE._loader_config_path(), vendor_preferred)
                self.assertEqual(MODULE._loader_write_config_path(), user_preferred)
                user_legacy.write_text('default_sched = "scx_p2dq"\n', encoding="utf-8")
                self.assertEqual(MODULE._loader_config_path(), user_legacy)
                self.assertEqual(MODULE._loader_write_config_path(), user_legacy)

    def test_save_default_seeds_user_override_from_vendor_template_and_restore_reveals_vendor(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            user_config = root / "etc/scx_loader/config.toml"
            vendor_config = root / "usr/share/scx_loader/config.toml"
            vendor_config.parent.mkdir(parents=True)
            vendor_text = """default_sched = "scx_cosmos"
default_mode = "Auto"

[scheds.scx_lavd]
gaming_mode = ["--performance", "--pinned-slice-us", "500"]

[scheds.scx_bpfland]
lowlatency_mode = ["-m", "performance", "-w"]
"""
            vendor_config.write_text(vendor_text, encoding="utf-8")
            state_file = root / "state.json"
            paths = (
                user_config,
                root / "etc/scx_loader.toml",
                vendor_config,
                root / "usr/share/scx_loader.toml",
            )
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/scxctl"), \
                 patch.object(MODULE, "discover_available_schedulers", return_value={"lavd"}), \
                 patch.object(MODULE, "LOADER_USER_CONFIG_CANDIDATES", paths[:2]), \
                 patch.object(MODULE, "LOADER_VENDOR_CONFIG_CANDIDATES", paths[2:]), \
                 patch.object(MODULE, "LOADER_CONFIG_CANDIDATES", paths):
                result = MODULE.save_loader_default("lavd", "gaming", state_file=state_file)
                saved = user_config.read_text(encoding="utf-8")
                restored = MODULE.restore_loader_config(state_file)
            self.assertEqual(result["path"], str(user_config))
            self.assertIn('gaming_mode = ["--performance", "--pinned-slice-us", "500"]', saved)
            self.assertIn('lowlatency_mode = ["-m", "performance", "-w"]', saved)
            self.assertEqual(restored, {"restored": 1, "conflicts": 0})
            self.assertFalse(user_config.exists())
            self.assertEqual(vendor_config.read_text(encoding="utf-8"), vendor_text)


class LoaderRollbackTests(unittest.TestCase):
    def test_restore_loader_service_restores_enabled_and_active_independently(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "loader-state.json"
            state_file.write_text(
                MODULE.json.dumps({
                    "version": 1,
                    "service": {
                        "was_enabled": False,
                        "was_active": False,
                        "expected_enabled": True,
                        "expected_active": True,
                    },
                }),
                encoding="utf-8",
            )
            state = {"enabled": True, "active": True}

            def run(args, timeout=20):
                if args[1] == "disable":
                    state["enabled"] = False
                elif args[1] == "enable":
                    state["enabled"] = True
                elif args[1] == "stop":
                    state["active"] = False
                elif args[1] == "start":
                    state["active"] = True
                return type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()

            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "systemd_unit_enabled", side_effect=lambda unit: state["enabled"]), \
                 patch.object(MODULE, "systemd_unit_active", side_effect=lambda unit: state["active"]), \
                 patch.object(MODULE, "_run", side_effect=run):
                result = MODULE.restore_loader_service(state_file)
        self.assertEqual(result, {"restored": 1, "conflicts": 0})
        self.assertEqual(state, {"enabled": False, "active": False})
        self.assertFalse(state_file.exists())

    def test_restore_loader_service_preserves_external_state_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "loader-state.json"
            state_file.write_text(
                MODULE.json.dumps({
                    "service": {
                        "was_enabled": False,
                        "was_active": False,
                        "expected_enabled": True,
                        "expected_active": True,
                    },
                }),
                encoding="utf-8",
            )
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "systemd_unit_enabled", return_value=False), \
                 patch.object(MODULE, "systemd_unit_active", return_value=True), \
                 patch.object(MODULE, "_run") as run:
                result = MODULE.restore_loader_service(state_file)
                state_exists = state_file.exists()
            self.assertEqual(result, {"restored": 0, "conflicts": 1})
            run.assert_not_called()
            self.assertTrue(state_exists)

    def test_enable_loader_validates_config_before_creating_service_recovery_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "loader-state.json"
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "require_sched_ext_support"), \
                 patch.object(MODULE, "ensure_loader_exclusive"), \
                 patch.object(MODULE, "systemd_unit_exists", return_value=True), \
                 patch.object(MODULE, "save_loader_default", side_effect=ValueError("invalid scheduler")):
                with self.assertRaises(ValueError):
                    MODULE.enable_loader("lavd", "gaming", state_file=state_file)
        self.assertFalse(state_file.exists())


class AutomaticKernelPreflightTests(unittest.TestCase):
    def test_auto_configure_skips_sched_ext_when_runtime_sysfs_is_absent(self):
        with patch.object(MODULE.os, "geteuid", return_value=0), \
             patch.object(MODULE, "detect_kernel_capabilities", return_value={
                 "sched_ext": {
                     "compiled": True,
                     "sysfs_present": False,
                     "active": False,
                     "state": "unknown",
                 },
                 "bore": {"compiled": False, "available": False},
             }):
            result = MODULE.auto_configure()
        self.assertEqual(result["sched_ext"]["status"], "skipped")
        self.assertIn("sysfs", result["sched_ext"]["reason"].lower())





class AutomaticSwitchRollbackTests(unittest.TestCase):
    def test_enable_loader_restores_config_when_systemd_activation_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "loader-state.json"
            command_result = type(
                "CommandResult",
                (),
                {"returncode": 1, "stdout": "", "stderr": "activation failed"},
            )()
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "require_sched_ext_support"), \
                 patch.object(MODULE, "ensure_loader_exclusive"), \
                 patch.object(MODULE, "systemd_unit_exists", return_value=True), \
                 patch.object(MODULE, "save_loader_default", return_value={"path": "/etc/scx_loader/config.toml"}), \
                 patch.object(MODULE, "systemd_unit_enabled", return_value=False), \
                 patch.object(MODULE, "systemd_unit_active", return_value=False), \
                 patch.object(MODULE, "_run", return_value=command_result), \
                 patch.object(MODULE, "restore_loader_service", return_value={"restored": 1, "conflicts": 0}) as restore_service, \
                 patch.object(MODULE, "restore_loader_config", return_value={"restored": 1, "conflicts": 0}) as restore_config:
                with self.assertRaises(RuntimeError):
                    MODULE.enable_loader("lavd", "gaming", state_file=state_file)
        restore_service.assert_called_once_with(state_file)
        restore_config.assert_called_once_with(state_file)

    def test_auto_switch_failure_restores_config_service_and_previous_scheduler(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "vendor-config.toml"
            config.write_text("", encoding="utf-8")
            command_result = type(
                "CommandResult",
                (),
                {"returncode": 0, "stdout": "restored default", "stderr": ""},
            )()
            with patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "detect_kernel_capabilities", return_value={
                     "sched_ext": {
                         "compiled": True,
                         "sysfs_present": True,
                         "active": True,
                         "state": "enabled",
                     },
                     "bore": {"available": False, "compiled": False},
                 }), \
                 patch.object(MODULE, "systemd_unit_exists", return_value=True), \
                 patch.object(MODULE, "ensure_loader_exclusive"), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/scxctl"), \
                 patch.object(MODULE, "discover_available_schedulers", return_value={"lavd"}), \
                 patch.object(MODULE, "_loader_config_path", return_value=config), \
                 patch.object(MODULE, "enable_loader", return_value={"enabled": True}), \
                 patch.object(MODULE, "switch_scheduler", side_effect=RuntimeError("scheduler switch failed")), \
                 patch.object(MODULE, "_load_state", return_value={"service": {"was_active": True}}), \
                 patch.object(MODULE, "restore_loader_service", return_value={"restored": 1, "conflicts": 0}) as restore_service, \
                 patch.object(MODULE, "restore_loader_config", return_value={"restored": 1, "conflicts": 0}) as restore_config, \
                 patch.object(MODULE, "_run", return_value=command_result) as run:
                result = MODULE.auto_configure()
        self.assertEqual(result["sched_ext"]["status"], "error")
        self.assertEqual(result["sched_ext"]["rollback"]["service"]["restored"], 1)
        self.assertEqual(result["sched_ext"]["rollback"]["configuration"]["restored"], 1)
        self.assertTrue(result["sched_ext"]["rollback"]["scheduler"]["restored"])
        restore_service.assert_called_once_with()
        restore_config.assert_called_once_with()
        run.assert_called_once_with(["/usr/bin/scxctl", "restore"], timeout=60)




if __name__ == "__main__":
    unittest.main()
