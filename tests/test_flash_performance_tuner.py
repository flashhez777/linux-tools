#!/usr/bin/env python3
import json
import importlib.util
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-performance-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_performance_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)





class CpuInstallerIdentityTests(unittest.TestCase):
    def test_cpu_engine_exposes_a_stable_installer_identity(self):
        self.assertEqual(MODULE.INSTALL_ID, "FLASH_PERFORMANCE_TUNER_V1")


class CpuArchitectureEngineTests(unittest.TestCase):
    def test_cpu_field_parser_extracts_vendor_model_and_microcode(self):
        capabilities = MODULE.parse_cpu_capabilities(
            "vendor_id : GenuineIntel\nmodel name : Example CPU\nmicrocode : 0xabc\nflags : avx2\n"
        )
        self.assertEqual(capabilities["vendor"], "GenuineIntel")
        self.assertEqual(capabilities["model"], "Example CPU")
        self.assertEqual(capabilities["microcode"], "0xabc")

    def test_cache_size_parser_handles_binary_units_and_rejects_bad_values(self):
        self.assertEqual(MODULE.parse_cache_size_bytes("32K"), 32 * 1024)
        self.assertEqual(MODULE.parse_cache_size_bytes("2M"), 2 * 1024 ** 2)
        self.assertEqual(MODULE.parse_cache_size_bytes("1G"), 1024 ** 3)
        self.assertEqual(MODULE.parse_cache_size_bytes("unknown"), 0)

    def test_detects_avx512_and_amx_without_inventing_unsupported_features(self):
        cpuinfo = """vendor_id : GenuineIntel
model name : Example Hybrid CPU
microcode : 0x123
flags : fpu sse4_2 avx avx2 avx512f avx512_vnni amx_tile amx_int8
"""
        capabilities = MODULE.parse_cpu_capabilities(cpuinfo)
        self.assertEqual(capabilities["vendor"], "GenuineIntel")
        self.assertEqual(capabilities["model"], "Example Hybrid CPU")
        self.assertEqual(capabilities["microcode"], "0x123")
        self.assertEqual(capabilities["vector_tier"], "avx512")
        self.assertEqual(capabilities["matrix_engine"], "amx")
        self.assertIn("avx512_vnni", capabilities["instruction_features"])
        self.assertIn("amx_int8", capabilities["instruction_features"])
        self.assertNotIn("avx512_bf16", capabilities["instruction_features"])

    def test_detects_arm_sve_and_neon_features(self):
        capabilities = MODULE.parse_cpu_capabilities(
            "CPU implementer : 0x41\nModel : Example ARM CPU\nFeatures : fp asimd sve sve2\n"
        )
        self.assertEqual(capabilities["vector_tier"], "sve2")
        self.assertIn("asimd", capabilities["instruction_features"])
        self.assertIn("sve2", capabilities["instruction_features"])

    def test_missing_cpu_flags_reports_unknown_features_without_guessing(self):
        capabilities = MODULE.parse_cpu_capabilities("model name : Generic CPU\n")
        self.assertEqual(capabilities["vector_tier"], "scalar")
        self.assertEqual(capabilities["matrix_engine"], "none")
        self.assertFalse(capabilities["kernel_reported_features"])
        self.assertEqual(capabilities["instruction_features"], [])

    def test_cache_topology_deduplicates_shared_last_level_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for cpu in (0, 1):
                cache = root / f"cpu{cpu}" / "cache" / "index3"
                cache.mkdir(parents=True)
                (cache / "level").write_text("3", encoding="utf-8")
                (cache / "type").write_text("Unified", encoding="utf-8")
                (cache / "size").write_text("8M", encoding="utf-8")
                (cache / "shared_cpu_list").write_text("0-1", encoding="utf-8")
            topology = MODULE.discover_cpu_cache_topology(root)
        self.assertEqual(len(topology["cache_domains"]), 1)
        self.assertEqual(topology["last_level_cache_bytes"], 8 * 1024 * 1024)
        self.assertEqual(topology["last_level_cache_kib"], 8192)

    def test_omp_and_mkl_hints_use_fixed_maximum_thread_count(self):
        topology = {
            "architecture": "hybrid", "source": "test",
            "performance_cpus": [0, 1], "efficiency_cpus": [2, 3],
            "low_power_efficiency_cpus": [], "type_groups": {},
            "physical_core_count": 4, "logical_cpu_count": 4, "smt_enabled": False,
        }
        capabilities = {
            "vendor": "GenuineIntel", "model": "Test", "vector_tier": "avx2",
            "matrix_engine": "none", "instruction_features": ["avx2"],
        }
        caches = {"last_level_cache_kib": 4096}
        env = MODULE.build_thread_director_environment(
            topology, 4, capabilities, caches
        )
        self.assertEqual(env["OMP_NUM_THREADS"], "4")
        self.assertEqual(env["OMP_DYNAMIC"], "FALSE")
        self.assertEqual(env["MKL_DYNAMIC"], "FALSE")
        self.assertEqual(env["OMP_PLACES"], "cores")
        self.assertEqual(env["OMP_PROC_BIND"], "spread")
        self.assertEqual(env["OMP_DYNAMIC"], "FALSE")
        self.assertEqual(env["MKL_DYNAMIC"], "FALSE")
        self.assertEqual(env["FLASH_CPU_VECTOR_TIER"], "avx2")
        self.assertEqual(env["FLASH_CPU_ISA_FEATURES"], "avx2")
        self.assertEqual(env["FLASH_CPU_L3_CACHE_KIB"], "4096")


class NumaTopologyTests(unittest.TestCase):
    def test_discovers_node_cpu_memory_and_distance_topology(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            numa = root / "node"
            cpu = root / "cpu"
            cpu.mkdir()
            (cpu / "online").write_text("0-3", encoding="utf-8")
            for node_id, cpulist, memory, distances in (
                (0, "0-1", "Node 0 MemTotal: 1048576 kB", "10 21"),
                (1, "2-4", "Node 1 MemTotal: 2097152 kB", "21 10"),
            ):
                node = numa / f"node{node_id}"
                node.mkdir(parents=True)
                (node / "cpulist").write_text(cpulist, encoding="utf-8")
                (node / "meminfo").write_text(memory, encoding="utf-8")
                (node / "distance").write_text(distances, encoding="utf-8")
            result = MODULE.discover_numa_topology(numa, cpu)
        self.assertTrue(result["available"])
        self.assertEqual(result["node_count"], 2)
        self.assertEqual(result["nodes"][0]["cpu_list"], "0-1")
        self.assertEqual(result["nodes"][1]["cpu_list"], "2-3")
        self.assertEqual(result["nodes"][0]["memory_total_kib"], 1048576)
        self.assertEqual(result["nodes"][0]["distances"], [10, 21])

    def test_missing_numa_sysfs_is_reported_without_inventing_nodes(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = MODULE.discover_numa_topology(Path(temporary) / "missing", Path(temporary))
        self.assertFalse(result["available"])
        self.assertEqual(result["node_count"], 0)
        self.assertEqual(result["nodes"], [])

    def test_thread_environment_exports_detected_numa_placement_hints(self):
        topology = {
            "architecture": "hybrid", "source": "test",
            "performance_cpus": [0, 1], "efficiency_cpus": [2, 3],
            "low_power_efficiency_cpus": [], "type_groups": {},
            "physical_core_count": 4, "logical_cpu_count": 4, "smt_enabled": False,
        }
        numa = {"available": True, "node_count": 2, "nodes": [
            {"id": 0, "cpu_list": "0-1", "memory_total_kib": 1024},
            {"id": 1, "cpu_list": "2-3", "memory_total_kib": 2048},
        ]}
        env = MODULE.build_thread_director_environment(
            topology, 4,
            {"vendor": "Test", "model": "Test", "vector_tier": "avx2",
             "matrix_engine": "none", "instruction_features": []},
            {"last_level_cache_kib": 4096}, numa,
        )
        self.assertEqual(env["FLASH_NUMA_AWARE"], "1")
        self.assertEqual(env["FLASH_NUMA_NODE_COUNT"], "2")
        self.assertEqual(env["FLASH_NUMA_NODE_CPUS"], "node0:0-1;node1:2-3")
        self.assertEqual(env["FLASH_NUMA_NODE_MEMORY_KIB"], "node0:1024;node1:2048")


class IntelHwpDynamicBoostTests(unittest.TestCase):
    def test_enables_dynamic_boost_and_saves_rollback_state_before_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            control = root / "hwp_dynamic_boost"
            control.write_text("0", encoding="utf-8")
            state_file = root / "state.json"
            state = {"manager": "none"}
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root), \
                 patch.object(MODULE, "STATE_FILE", state_file):
                result = MODULE.apply_hwp_dynamic_boost(state, "none")
                saved = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertTrue(result["enabled"])
            self.assertEqual(control.read_text().strip(), "1")
            self.assertEqual(saved["hwp_dynamic_boost"]["original"], "0")
            self.assertEqual(saved["hwp_dynamic_boost"]["applied"], "1")

    def test_restore_only_reverts_value_still_owned_by_flash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            control = root / "hwp_dynamic_boost"
            control.write_text("1", encoding="utf-8")
            state = {"hwp_dynamic_boost": {"path": str(control), "original": "0", "applied": "1"}}
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root):
                self.assertTrue(MODULE.restore_hwp_dynamic_boost(state))
                self.assertEqual(control.read_text().strip(), "0")
                self.assertFalse(MODULE.restore_hwp_dynamic_boost(state))
            self.assertEqual(control.read_text().strip(), "0")

    def test_dynamic_boost_is_not_changed_when_another_manager_owns_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            control = root / "hwp_dynamic_boost"
            control.write_text("0", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root):
                result = MODULE.apply_hwp_dynamic_boost({"manager": "tlp"}, "tlp")
            self.assertFalse(result["enabled"])
            self.assertEqual(control.read_text().strip(), "0")

    def test_driver_status_reads_amd_preferred_core_and_intel_hwp_attributes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel"
            intel.mkdir()
            (intel / "status").write_text("active", encoding="utf-8")
            (intel / "hwp_dynamic_boost").write_text("1", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "scaling_driver").write_text("amd-pstate", encoding="utf-8")
            (policy / "amd_pstate_prefcore_ranking").write_text("0:255 1:190", encoding="utf-8")
            result = MODULE.collect_cpu_driver_status(intel, cpufreq)
        self.assertEqual(result["intel_pstate"]["status"], "active")
        self.assertEqual(result["intel_pstate"]["hwp_dynamic_boost"], "1")
        self.assertEqual(result["policy_controls"][0]["amd_pstate"]["amd_pstate_prefcore_ranking"], "0:255 1:190")


class CgroupMemoryBudgetTests(unittest.TestCase):

    def test_child_cgroup_budget_is_clamped_by_parent_slice_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "cgroup"
            parent = root / "user.slice"
            child = parent / "app.scope"
            child.mkdir(parents=True)
            (parent / "memory.max").write_text(str(4 * 1024 * 1024 * 1024), encoding="utf-8")
            (parent / "memory.current").write_text(str(3 * 1024 * 1024 * 1024), encoding="utf-8")
            (child / "memory.max").write_text(str(8 * 1024 * 1024 * 1024), encoding="utf-8")
            (child / "memory.current").write_text(str(2 * 1024 * 1024 * 1024), encoding="utf-8")
            proc_cgroup = Path(temporary) / "proc-cgroup"
            proc_cgroup.write_text("0::/user.slice/app.scope\n", encoding="utf-8")
            with patch.object(MODULE, "CGROUP_ROOT", root), \
                 patch.object(MODULE, "PROC_CGROUP_FILE", proc_cgroup):
                limit, current = MODULE.current_cgroup_memory_budget()
            self.assertEqual(limit, 4 * 1024 * 1024)
            self.assertEqual(limit - current, 1 * 1024 * 1024)


    def test_worker_budget_uses_available_cgroup_memory_not_host_free_memory(self):
        host = {
            "total_kib": 16 * 1024 * 1024,
            "available_kib": 8 * 1024 * 1024,
            "used_percent": 50.0,
            "swap_total_kib": 0,
            "swap_free_kib": 0,
        }
        effective = MODULE.apply_cgroup_memory_limit(
            host, 4 * 1024 * 1024, 3 * 1024 * 1024
        )
        self.assertEqual(effective["total_kib"], 4 * 1024 * 1024)
        self.assertEqual(effective["available_kib"], 1 * 1024 * 1024)
        self.assertEqual(effective["cgroup_available_kib"], 1 * 1024 * 1024)

    def test_unlimited_cgroup_does_not_change_host_memory_values(self):
        host = {
            "total_kib": 16 * 1024 * 1024,
            "available_kib": 8 * 1024 * 1024,
            "used_percent": 50.0,
            "swap_total_kib": 0,
            "swap_free_kib": 0,
        }
        effective = MODULE.apply_cgroup_memory_limit(host, None, None)
        self.assertEqual(effective["total_kib"], host["total_kib"])
        self.assertEqual(effective["available_kib"], host["available_kib"])


class PowerManagerDetectionTests(unittest.TestCase):
    def run_manager_probe(self, active_services):
        from types import SimpleNamespace

        def fake_run(command, **_kwargs):
            service = command[-1]
            return SimpleNamespace(
                returncode=0 if service in active_services else 3
            )

        with (
            patch.object(MODULE.shutil, "which", side_effect=lambda name:
                "/usr/bin/systemctl" if name == "systemctl" else
                "/usr/bin/powerprofilesctl" if name == "powerprofilesctl" else None
            ),
            patch.object(MODULE.subprocess, "run", side_effect=fake_run),
        ):
            return MODULE.manager_state()

    def test_tlp_takes_precedence_over_other_detected_managers(self):
        self.assertEqual(
            self.run_manager_probe({
                "tlp.service", "power-profiles-daemon.service"
            }),
            "tlp",
        )

    def test_detects_auto_cpufreq_as_external_cpu_manager(self):
        self.assertEqual(
            self.run_manager_probe({"auto-cpufreq.service"}),
            "auto-cpufreq",
        )

    def test_detects_tuned_as_external_cpu_manager(self):
        self.assertEqual(
            self.run_manager_probe({"tuned.service"}),
            "tuned",
        )

    def test_power_profiles_daemon_uses_supported_profile_backend(self):
        self.assertEqual(
            self.run_manager_probe({"power-profiles-daemon.service"}),
            "power-profiles",
        )

    def test_no_active_manager_allows_cpu_freq_policy(self):
        self.assertEqual(self.run_manager_probe(set()), "none")


class PowerManagerTakeoverTests(unittest.TestCase):
    def test_parse_systemd_properties(self):
        parsed = MODULE.parse_systemd_properties(
            "LoadState=loaded\nUnitFileState=enabled\nActiveState=active\n"
        )
        self.assertEqual(parsed["LoadState"], "loaded")
        self.assertEqual(parsed["UnitFileState"], "enabled")
        self.assertEqual(parsed["ActiveState"], "active")

    def test_takeover_masks_active_known_power_managers_and_skips_missing_services(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "manager-takeover.json"
            states = {
                "tlp.service": {
                    "LoadState": "loaded",
                    "UnitFileState": "enabled",
                    "ActiveState": "active",
                },
                "power-profiles-daemon.service": {
                    "LoadState": "not-found",
                    "UnitFileState": "not-found",
                    "ActiveState": "inactive",
                },
            }

            def fake_run(command, **_kwargs):
                if command[1] == "show":
                    values = states.get(command[2])
                    if not values:
                        return SimpleNamespace(returncode=1, stdout="", stderr="")
                    output = "".join(f"{key}={value}\n" for key, value in values.items())
                    return SimpleNamespace(returncode=0, stdout=output, stderr="")
                if command[1] == "mask":
                    service = command[-1]
                    states[service]["UnitFileState"] = "masked"
                    states[service]["ActiveState"] = "inactive"
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                if command[1] == "daemon-reload":
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with patch.object(MODULE, "MANAGER_TAKEOVER_FILE", state_file), \
                 patch.object(MODULE, "BASE", Path(temporary)), \
                 patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/systemctl"), \
                 patch.object(MODULE.subprocess, "run", side_effect=fake_run):
                result = MODULE.takeover_power_managers()
                saved = json.loads(state_file.read_text(encoding="utf-8"))

            self.assertTrue(result["ok"])
            self.assertEqual(result["changed"], ["tlp.service"])
            self.assertEqual(states["tlp.service"]["UnitFileState"], "masked")
            self.assertEqual(saved["units"][0]["unit_file_state"], "enabled")
            self.assertEqual(saved["units"][0]["active_state"], "active")

    def test_release_takes_only_flash_masked_managers_back_to_original_state(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "manager-takeover.json"
            state_file.write_text(json.dumps({
                "version": 1,
                "units": [{
                    "service": "tlp.service",
                    "load_state": "loaded",
                    "unit_file_state": "enabled",
                    "active_state": "active",
                }],
            }), encoding="utf-8")
            states = {
                "tlp.service": {
                    "LoadState": "loaded",
                    "UnitFileState": "masked",
                    "ActiveState": "inactive",
                }
            }

            def fake_run(command, **_kwargs):
                if command[1] == "show":
                    values = states[command[2]]
                    return SimpleNamespace(
                        returncode=0,
                        stdout="".join(f"{key}={value}\n" for key, value in values.items()),
                        stderr="",
                    )
                service = command[-1]
                if command[1] == "unmask":
                    states[service]["UnitFileState"] = "disabled"
                elif command[1] == "enable":
                    states[service]["UnitFileState"] = "enabled"
                elif command[1] == "start":
                    states[service]["ActiveState"] = "active"
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with patch.object(MODULE, "MANAGER_TAKEOVER_FILE", state_file), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/systemctl"), \
                 patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE.subprocess, "run", side_effect=fake_run):
                result = MODULE.release_power_managers()

            self.assertTrue(result["ok"])
            self.assertEqual(result["restored"], ["tlp.service"])
            self.assertEqual(states["tlp.service"]["UnitFileState"], "enabled")
            self.assertEqual(states["tlp.service"]["ActiveState"], "active")
            self.assertFalse(state_file.exists())

    def test_release_does_not_unmask_service_changed_by_another_admin(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "manager-takeover.json"
            state_file.write_text(json.dumps({
                "version": 1,
                "units": [{
                    "service": "tlp.service",
                    "load_state": "loaded",
                    "unit_file_state": "enabled",
                    "active_state": "active",
                }],
            }), encoding="utf-8")
            states = {"tlp.service": {
                "LoadState": "loaded",
                "UnitFileState": "disabled",
                "ActiveState": "inactive",
            }}

            def fake_run(command, **_kwargs):
                if command[1] == "show":
                    values = states[command[2]]
                    return SimpleNamespace(
                        returncode=0,
                        stdout="".join(f"{key}={value}\n" for key, value in values.items()),
                        stderr="",
                    )
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with patch.object(MODULE, "MANAGER_TAKEOVER_FILE", state_file), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/systemctl"), \
                 patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE.subprocess, "run", side_effect=fake_run) as runner:
                result = MODULE.release_power_managers()

            self.assertTrue(result["ok"])
            self.assertIn("no longer FLASH-masked", result["skipped"][0])
            self.assertFalse(any(call.args[0][1] == "unmask" for call in runner.call_args_list))
            self.assertFalse(state_file.exists())


class MaximumPerformanceLimitTests(unittest.TestCase):
    def test_sets_intel_max_perf_pct_and_policy_maximum_to_hardware_reported_ceiling(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "max_perf_pct").write_text("90", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "cpuinfo_max_freq").write_text("5200000", encoding="utf-8")
            (policy / "scaling_max_freq").write_text("3600000", encoding="utf-8")
            state_file = root / "state.json"
            state = {"manager": "none"}
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq), \
                 patch.object(MODULE, "STATE_FILE", state_file):
                result = MODULE.apply_maximum_performance_limits(state)

            self.assertEqual((intel / "max_perf_pct").read_text().strip(), "100")
            self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "5200000")
            self.assertEqual(len(result["applied"]), 2)
            self.assertEqual(state["performance_limits"]["intel_pstate_max_perf_pct"]["original"], "90")
            self.assertEqual(state["performance_limits"]["policy_max_freq"][str(policy)]["original"], "3600000")

    def test_restores_only_limits_that_still_match_flash_last_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            maximum = intel / "max_perf_pct"
            maximum.write_text("100", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            scaling = policy / "scaling_max_freq"
            scaling.write_text("5000000", encoding="utf-8")
            state = {
                "performance_limits": {
                    "intel_pstate_max_perf_pct": {
                        "path": str(maximum), "original": "80", "applied": "100"
                    },
                    "policy_max_freq": {
                        str(policy): {
                            "path": str(scaling), "original": "3400000", "applied": "5000000"
                        }
                    },
                }
            }
            scaling.write_text("4200000", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq):
                restored = MODULE.restore_maximum_performance_limits(state)

            self.assertEqual(maximum.read_text().strip(), "80")
            self.assertEqual(scaling.read_text().strip(), "4200000")
            self.assertEqual(restored, [str(maximum)])

    def test_skips_maximum_limit_writes_when_flash_does_not_own_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "max_perf_pct").write_text("80", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", root / "cpufreq"), \
                 patch.object(MODULE, "STATE_FILE", root / "state.json"):
                result = MODULE.apply_maximum_performance_limits({"manager": "tlp"})
            self.assertEqual(result["applied"], [])
            self.assertEqual((intel / "max_perf_pct").read_text().strip(), "80")





class MaximumFrequencyLockTests(unittest.TestCase):
    def test_lock_raises_minimum_to_hardware_maximum_for_intel_and_cpufreq(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "max_perf_pct").write_text("90", encoding="utf-8")
            (intel / "min_perf_pct").write_text("20", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "cpuinfo_max_freq").write_text("5200000", encoding="utf-8")
            (policy / "scaling_max_freq").write_text("4000000", encoding="utf-8")
            (policy / "scaling_min_freq").write_text("800000", encoding="utf-8")
            state = {"manager": "none"}
            state_file = root / "state.json"
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq), \
                 patch.object(MODULE, "STATE_FILE", state_file):
                result = MODULE.apply_maximum_performance_limits(state, lock_minimum=True)

            self.assertEqual((intel / "max_perf_pct").read_text().strip(), "100")
            self.assertEqual((intel / "min_perf_pct").read_text().strip(), "100")
            self.assertEqual((policy / "scaling_max_freq").read_text().strip(), "5200000")
            self.assertEqual((policy / "scaling_min_freq").read_text().strip(), "5200000")
            self.assertEqual(
                state["performance_limits"]["intel_pstate_min_perf_pct"]["original"], "20"
            )
            self.assertEqual(
                state["performance_limits"]["policy_min_freq"][str(policy)]["original"], "800000"
            )
            self.assertEqual(result["frequency_lock"]["enabled"], True)

    def test_frequency_lock_keeps_the_first_original_values_across_daemon_cycles(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "max_perf_pct").write_text("100", encoding="utf-8")
            (intel / "min_perf_pct").write_text("100", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "cpuinfo_max_freq").write_text("5000000", encoding="utf-8")
            (policy / "scaling_max_freq").write_text("5000000", encoding="utf-8")
            (policy / "scaling_min_freq").write_text("5000000", encoding="utf-8")
            state = {"manager": "none"}
            state_file = root / "state.json"
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq), \
                 patch.object(MODULE, "STATE_FILE", state_file):
                MODULE.apply_maximum_performance_limits(state, lock_minimum=True)
                MODULE.apply_maximum_performance_limits(state, lock_minimum=True)

            self.assertEqual(
                state["performance_limits"]["policy_min_freq"][str(policy)]["original"], "5000000"
            )
            self.assertEqual(
                state["performance_limits"]["policy_max_freq"][str(policy)]["original"], "5000000"
            )

    def test_frequency_lock_restores_minimum_before_maximum_and_only_while_owned(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            min_pct = intel / "min_perf_pct"
            max_pct = intel / "max_perf_pct"
            min_pct.write_text("100", encoding="utf-8")
            max_pct.write_text("100", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            scaling_min = policy / "scaling_min_freq"
            scaling_max = policy / "scaling_max_freq"
            scaling_min.write_text("5200000", encoding="utf-8")
            scaling_max.write_text("5200000", encoding="utf-8")
            state = {
                "performance_limits": {
                    "intel_pstate_min_perf_pct": {
                        "path": str(min_pct), "original": "20", "applied": "100"
                    },
                    "intel_pstate_max_perf_pct": {
                        "path": str(max_pct), "original": "90", "applied": "100"
                    },
                    "policy_min_freq": {
                        str(policy): {
                            "path": str(scaling_min), "original": "800000", "applied": "5200000"
                        }
                    },
                    "policy_max_freq": {
                        str(policy): {
                            "path": str(scaling_max), "original": "4000000", "applied": "5200000"
                        }
                    },
                }
            }
            real_write = MODULE.write_text
            writes = []

            def kernel_aware_write(path, value):
                path = Path(path)
                if path == scaling_max and int(value) < int(scaling_min.read_text().strip()):
                    return False
                writes.append(path)
                return real_write(path, value)

            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq), \
                 patch.object(MODULE, "write_text", side_effect=kernel_aware_write):
                restored = MODULE.restore_maximum_performance_limits(state)

            self.assertEqual(scaling_min.read_text().strip(), "800000")
            self.assertEqual(scaling_max.read_text().strip(), "4000000")
            self.assertEqual(min_pct.read_text().strip(), "20")
            self.assertEqual(max_pct.read_text().strip(), "90")
            self.assertLess(writes.index(scaling_min), writes.index(scaling_max))
            self.assertIn(str(scaling_min), restored)
            self.assertIn(str(scaling_max), restored)

    def test_disabled_frequency_lock_keeps_minimum_flexible(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "max_perf_pct").write_text("90", encoding="utf-8")
            (intel / "min_perf_pct").write_text("20", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "cpuinfo_max_freq").write_text("5000000", encoding="utf-8")
            (policy / "scaling_max_freq").write_text("4000000", encoding="utf-8")
            (policy / "scaling_min_freq").write_text("800000", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", cpufreq), \
                 patch.object(MODULE, "STATE_FILE", root / "state.json"):
                result = MODULE.apply_maximum_performance_limits(
                    {"manager": "none"}, lock_minimum=False
                )
            self.assertEqual((intel / "min_perf_pct").read_text().strip(), "20")
            self.assertEqual((policy / "scaling_min_freq").read_text().strip(), "800000")
            self.assertFalse(result["frequency_lock"]["enabled"])

    def test_frequency_lock_is_skipped_when_another_manager_owns_cpu_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "min_perf_pct").write_text("20", encoding="utf-8")
            cpufreq = root / "cpufreq"
            policy = cpufreq / "policy0"
            policy.mkdir(parents=True)
            (policy / "scaling_min_freq").write_text("800000", encoding="utf-8")
            result = MODULE.apply_maximum_performance_limits(
                {"manager": "tlp"}, lock_minimum=True
            )
            self.assertFalse(result["frequency_lock"]["enabled"])
            self.assertEqual((intel / "min_perf_pct").read_text().strip(), "20")
            self.assertEqual((policy / "scaling_min_freq").read_text().strip(), "800000")


class CpuListTests(unittest.TestCase):
    def test_counts_ranges_and_individual_cpus(self):
        self.assertEqual(MODULE.parse_cpu_list("0-3,6,8-9"), 7)

    def test_rejects_reversed_range(self):
        with self.assertRaises(ValueError):
            MODULE.parse_cpu_list("4-2")


class AdaptivePolicyTests(unittest.TestCase):
    def test_ac_load_uses_performance_when_supported_and_cool(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 55.0, False
            ),
            "performance",
        )

    def test_maximum_performance_is_selected_even_on_battery_when_thermally_safe(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                False, False, None, False
            ),
            "performance",
        )

    def test_thermal_conditions_do_not_downgrade_performance_governor(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 90.0, False
            ),
            "performance",
        )

    def test_performance_epp_is_selected_when_supported(self):
        self.assertEqual(
            MODULE.choose_epp(
                ["power", "balance_performance", "performance"],
                False, False, None
            ),
            "performance",
        )

    def test_thermal_conditions_keep_maximum_performance_epp(self):
        self.assertEqual(
            MODULE.choose_epp(
                ["power", "balance_power", "balance_performance", "performance"],
                True, True, 90.0
            ),
            "performance",
        )

    def test_hot_cpu_still_uses_performance_governor_when_available(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 91.0, False
            ),
            "performance",
        )

    def test_unknown_temperature_selects_performance_policy(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, None, False
            ),
            "performance",
        )

    def test_low_memory_only_limits_parallel_jobs_not_cpu_governor(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 55.0, True
            ),
            "performance",
        )

    def test_epp_requires_explicit_performance_support(self):
        self.assertIsNone(MODULE.choose_epp(["power"], True, True, 50.0))
        self.assertIsNone(MODULE.choose_epp(["balance_power"], True, True, 50.0))
        self.assertIsNone(MODULE.choose_epp(["balance_performance"], True, True, 50.0))
        self.assertIsNone(MODULE.choose_epp([], True, True, 50.0))

    def test_governor_fallback_never_selects_powersave(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(["powersave", "schedutil"], True, True, 95.0, False),
            "schedutil",
        )
        self.assertIsNone(
            MODULE.choose_cpu_policy(["powersave"], True, True, 55.0, False)
        )

    def test_power_profiles_never_falls_back_to_balanced_or_power_saver(self):
        self.assertEqual(MODULE.choose_power_profile({"performance", "balanced", "power-saver"}), "performance")
        self.assertIsNone(MODULE.choose_power_profile({"balanced", "power-saver"}))

    def test_parallel_jobs_are_bounded_by_cpu_and_ram(self):
        self.assertEqual(MODULE.calculate_parallel_jobs(8, 8 * 1024 * 1024), 5)
        self.assertEqual(MODULE.calculate_parallel_jobs(16, 512 * 1024), 1)
        self.assertEqual(MODULE.calculate_parallel_jobs(2, 64 * 1024 * 1024), 2)
        self.assertEqual(
            MODULE.calculate_parallel_jobs(8, 8 * 1024 * 1024, True), 4
        )





class SwapDetectionTests(unittest.TestCase):
    def test_detects_zram_only(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/zram0                              partition       2097148         12345           100
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "zram")
        self.assertTrue(result["active"])
        self.assertEqual(result["zram_devices"], ["/dev/zram0"])

    def test_detects_disk_only(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/nvme0n1p3                          partition       4194304         1000            -2
/swapfile                               file            2097148         0               -3
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "disk")
        self.assertEqual(len(result["disk_devices"]), 2)

    def test_detects_mixed_swap_and_priority(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/zram0                              partition       2097148         12345           100
/dev/nvme0n1p3                          partition       4194304         1000            -2
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "mixed")
        self.assertTrue(result["zram_preferred"])

    def test_no_active_swap_is_not_classified(self):
        result = MODULE.parse_proc_swaps("Filename Type Size Used Priority\n")
        self.assertEqual(result["kind"], "none")
        self.assertFalse(result["active"])


class SwapRestoreTests(unittest.TestCase):
    def test_restore_recovers_original_vm_swappiness(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary) / "state"
            state_file = base / "original-state.json"
            swappiness_file = Path(temporary) / "swappiness"
            base.mkdir(parents=True)
            swappiness_file.write_text("60\n", encoding="utf-8")

            with (
                patch.object(MODULE, "BASE", base),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE, "SYSCTL_SWAPPINESS", swappiness_file),
                patch.object(MODULE, "manager_state", return_value="none"),
                patch.object(MODULE, "policy_dirs", return_value=[]),
            ):
                MODULE.snapshot_settings()
                swappiness_file.write_text("140\n", encoding="utf-8")
                messages = MODULE.restore_settings()

                self.assertEqual(swappiness_file.read_text().strip(), "60")
                self.assertFalse(state_file.exists())
                self.assertIn("Restored vm.swappiness: 60", messages)


class AdaptiveSwapPolicyTests(unittest.TestCase):
    def test_no_swap_leaves_swappiness_untouched(self):
        self.assertIsNone(MODULE.choose_swappiness("none", 10.0))

    def test_zram_uses_higher_swappiness_under_memory_pressure(self):
        self.assertEqual(MODULE.choose_swappiness("zram", 10.0, 60.0), 140)
        self.assertEqual(MODULE.choose_swappiness("zram", 30.0, 60.0), 100)

    def test_zram_thermal_guard_reduces_compression_pressure(self):
        self.assertEqual(MODULE.choose_swappiness("zram", 5.0, 90.0), 80)

    def test_disk_swap_is_more_conservative_than_zram(self):
        self.assertEqual(MODULE.choose_swappiness("disk", 10.0, 60.0), 80)
        self.assertEqual(MODULE.choose_swappiness("disk", 60.0, 60.0), 40)

    def test_zswap_disk_profile_remains_bounded(self):
        self.assertEqual(
            MODULE.choose_swappiness("disk", 5.0, 60.0, zswap_enabled=True),
            90,
        )

    def test_mixed_uses_zram_profile_only_when_zram_priority_is_higher(self):
        self.assertEqual(
            MODULE.choose_swappiness("mixed", 10.0, 60.0, zram_preferred=True),
            140,
        )
        self.assertEqual(
            MODULE.choose_swappiness("mixed", 10.0, 60.0, zram_preferred=False),
            80,
        )





class DesktopThreadSchedulingTests(unittest.TestCase):
    @staticmethod
    def make_proc_process(root, pid, name, tids, start):
        process = root / str(pid)
        task_root = process / "task"
        task_root.mkdir(parents=True)
        (process / "comm").write_text(name + "\n", encoding="utf-8")
        stat_tail = ["S"] + ["0"] * 18 + [str(start)]
        (process / "stat").write_text(
            f"{pid} ({name}) " + " ".join(stat_tail) + "\n", encoding="utf-8"
        )
        for offset, tid in enumerate(tids):
            thread = task_root / str(tid)
            thread.mkdir()
            thread_tail = ["S"] + ["0"] * 18 + [str(start + offset + 1)]
            (thread / "stat").write_text(
                f"{tid} ({name}) " + " ".join(thread_tail) + "\n", encoding="utf-8"
            )

    def test_only_dwm_and_picom_threads_receive_a_bounded_nice_boost_and_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100, 101], 1000)
            self.make_proc_process(root, 200, "picom", [200], 2000)
            self.make_proc_process(root, 300, "firefox", [300], 3000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0, 101: 4, 200: 0, 300: 0}

            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ),
            ):
                result = MODULE.tune_desktop_thread_scheduling()
                self.assertEqual(result["adjusted_threads"], 3)
                self.assertEqual([levels[tid] for tid in (100, 101, 200)], [-5, -5, -5])
                self.assertEqual(levels[300], 0)
                restored = MODULE.restore_desktop_thread_scheduling()
                self.assertEqual(restored["restored_threads"], 3)
                self.assertEqual([levels[tid] for tid in (100, 101, 200)], [0, 4, 0])
                self.assertEqual(levels[300], 0)

    def test_priority_state_is_saved_before_any_thread_is_reniced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100], 1000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0}
            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ) as setpriority,
                patch.object(MODULE, "save_tuner_state", return_value=False),
            ):
                result = MODULE.tune_desktop_thread_scheduling()
                self.assertEqual(result["adjusted_threads"], 0)
                setpriority.assert_not_called()
                self.assertEqual(levels[100], 0)

    def test_restore_does_not_overwrite_a_later_user_priority_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100], 1000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0}

            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ),
            ):
                MODULE.tune_desktop_thread_scheduling()
                levels[100] = -8
                MODULE.restore_desktop_thread_scheduling()
                self.assertEqual(levels[100], -8)



class CpuTopologyAndThreadDirectorTests(unittest.TestCase):
    @staticmethod
    def add_cpu(root, cpu_id, capacity, siblings):
        cpu = root / f"cpu{cpu_id}"
        topology = cpu / "topology"
        topology.mkdir(parents=True)
        (cpu / "cpu_capacity").write_text(str(capacity), encoding="utf-8")
        (topology / "thread_siblings_list").write_text(siblings, encoding="utf-8")

    def make_three_tier_topology(self, root):
        (root / "online").write_text("0-7", encoding="utf-8")
        for cpu_id, capacity, siblings in (
            (0, 1024, "0,4"), (4, 1024, "0,4"),
            (1, 1024, "1,5"), (5, 1024, "1,5"),
            (2, 512, "2,6"), (6, 512, "2,6"),
            (3, 256, "3,7"), (7, 256, "3,7"),
        ):
            self.add_cpu(root, cpu_id, capacity, siblings)

    def test_reads_intel_kernel_cpu_type_lists_for_p_and_e_cores(self):
        with tempfile.TemporaryDirectory() as temporary:
            cpu_root = Path(temporary) / "cpu"
            types_root = Path(temporary) / "types"
            (cpu_root / "online").parent.mkdir(parents=True, exist_ok=True)
            (cpu_root / "online").write_text("0-3", encoding="utf-8")
            for cpu in range(4):
                topology = cpu_root / f"cpu{cpu}" / "topology"
                topology.mkdir(parents=True)
                (topology / "thread_siblings_list").write_text(str(cpu), encoding="utf-8")
            for name, cpus in (("intel_core_0", "0-1"), ("intel_atom_0", "2-3")):
                type_dir = types_root / name
                type_dir.mkdir(parents=True)
                (type_dir / "cpulist").write_text(cpus, encoding="utf-8")
            topology = MODULE.discover_cpu_topology(cpu_root, types_root)
        self.assertEqual(topology["architecture"], "hybrid")
        self.assertEqual(topology["source"], "kernel-intel-cpu-types")
        self.assertEqual(topology["performance_cpus"], [0, 1])
        self.assertEqual(topology["efficiency_cpus"], [2, 3])
        self.assertEqual(topology["type_groups"]["intel_core_0"], [0, 1])

    def test_recognizes_explicit_low_power_efficient_kernel_cpu_type(self):
        with tempfile.TemporaryDirectory() as temporary:
            cpu_root = Path(temporary) / "cpu"
            types_root = Path(temporary) / "types"
            (cpu_root / "online").parent.mkdir(parents=True, exist_ok=True)
            (cpu_root / "online").write_text("0-5", encoding="utf-8")
            for cpu in range(6):
                topology = cpu_root / f"cpu{cpu}" / "topology"
                topology.mkdir(parents=True)
                (topology / "thread_siblings_list").write_text(str(cpu), encoding="utf-8")
            for name, cpus in (
                ("intel_core_0", "0-1"),
                ("intel_atom_3", "2-4"),
                ("intel_atom_lpe", "5"),
            ):
                type_dir = types_root / name
                type_dir.mkdir(parents=True)
                (type_dir / "cpulist").write_text(cpus, encoding="utf-8")
            topology = MODULE.discover_cpu_topology(cpu_root, types_root)
        self.assertEqual(topology["architecture"], "three-tier-hybrid")
        self.assertEqual(topology["performance_cpus"], [0, 1])
        self.assertEqual(topology["efficiency_cpus"], [2, 3, 4])
        self.assertEqual(topology["low_power_efficiency_cpus"], [5])

    def test_discovers_three_capacity_tiers_physical_cores_and_smt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_three_tier_topology(root)
            topology = MODULE.discover_cpu_topology(root)
        self.assertEqual(topology["architecture"], "three-tier-hybrid")
        self.assertEqual(topology["performance_cpus"], [0, 1, 4, 5])
        self.assertEqual(topology["efficiency_cpus"], [2, 6])
        self.assertEqual(topology["low_power_efficiency_cpus"], [3, 7])
        self.assertEqual(topology["physical_core_count"], 4)
        self.assertEqual(topology["logical_cpu_count"], 8)
        self.assertTrue(topology["smt_enabled"])

    def test_responsive_profile_uses_one_primary_thread_per_performance_core(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_three_tier_topology(root)
            topology = MODULE.discover_cpu_topology(root)
        self.assertEqual(
            MODULE.select_cpu_profile_cpu_set(topology, "responsive"),
            {0, 1},
        )

    def test_throughput_profile_uses_all_logical_cpus_including_smt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_three_tier_topology(root)
            topology = MODULE.discover_cpu_topology(root)
        self.assertEqual(
            MODULE.select_cpu_profile_cpu_set(topology, "throughput"),
            set(range(8)),
        )

    def test_background_profile_uses_efficiency_and_low_power_tiers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_three_tier_topology(root)
            topology = MODULE.discover_cpu_topology(root)
        self.assertEqual(
            MODULE.select_cpu_profile_cpu_set(topology, "background"),
            {2, 3, 6, 7},
        )

    def test_homogeneous_topology_does_not_invent_hybrid_core_types(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "online").write_text("0-1", encoding="utf-8")
            self.add_cpu(root, 0, 1024, "0")
            self.add_cpu(root, 1, 1024, "1")
            topology = MODULE.discover_cpu_topology(root)
        self.assertEqual(topology["architecture"], "homogeneous")
        self.assertEqual(topology["performance_cpus"], [0, 1])
        self.assertEqual(topology["efficiency_cpus"], [])

    def test_director_exports_openmp_core_aware_and_smt_hints(self):
        topology = {
            "architecture": "three-tier-hybrid",
            "logical_cpu_count": 8,
            "physical_core_count": 4,
            "smt_enabled": True,
            "performance_cpus": [0, 1, 4, 5],
            "efficiency_cpus": [2, 6],
            "low_power_efficiency_cpus": [3, 7],
        }
        env = MODULE.build_thread_director_environment(topology, jobs=6)
        self.assertEqual(env["FLASH_CPU_PERFORMANCE_CPUS"], "0-1,4-5")
        self.assertEqual(env["FLASH_CPU_EFFICIENCY_CPUS"], "2,6")
        self.assertEqual(env["FLASH_CPU_LPE_CPUS"], "3,7")
        self.assertEqual(env["FLASH_CPU_PHYSICAL_CORES"], "4")
        self.assertEqual(env["FLASH_CPU_LOGICAL_THREADS"], "8")
        self.assertEqual(env["FLASH_CPU_SMT_ENABLED"], "1")
        self.assertEqual(env["OMP_NUM_THREADS"], "6")
        self.assertEqual(env["OMP_PLACES"], "cores")
        self.assertEqual(env["OMP_PROC_BIND"], "spread")


class TurboBoostTests(unittest.TestCase):
    def test_intel_pstate_no_turbo_interface_requests_hardware_turbo_permission(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            intel = root / "intel_pstate"
            intel.mkdir()
            (intel / "no_turbo").write_text("1", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", intel):
                info = MODULE.turbo_control_info()
        self.assertEqual(info["path"], str(intel / "no_turbo"))
        self.assertEqual(info["enabled_value"], "0")

    def test_generic_cpufreq_boost_interface_is_used_when_intel_pstate_is_absent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "boost").write_text("0", encoding="utf-8")
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root / "missing"), \
                 patch.object(MODULE, "SYS_CPUFREQ_ROOT", root):
                info = MODULE.turbo_control_info()
        self.assertEqual(info["path"], str(root / "boost"))
        self.assertEqual(info["enabled_value"], "1")

    def test_turbo_permission_is_requested_even_when_hot_but_not_while_manager_owns_policy(self):
        for manager, temperature, expected in (("none", 95.0, True), ("tlp", 55.0, False)):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                turbo = root / "no_turbo"
                turbo.write_text("1", encoding="utf-8")
                with patch.object(MODULE, "INTEL_PSTATE_ROOT", root), \
                     patch.object(MODULE, "SYS_CPUFREQ_ROOT", root / "cpufreq"), \
                     patch.object(MODULE, "STATE_FILE", root / "state.json"):
                    state = {"turbo": {"path": str(turbo), "original": "1", "applied": None}}
                    result = MODULE.apply_turbo_boost(state, temperature, manager)
                self.assertEqual(result["enabled"], expected)
                self.assertEqual(turbo.read_text().strip(), "0" if expected else "1")

    def test_turbo_restore_only_reverts_the_value_flash_applied(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            turbo = root / "no_turbo"
            turbo.write_text("0", encoding="utf-8")
            state = {"turbo": {"path": str(turbo), "original": "1", "applied": "0"}}
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root):
                restored = MODULE.restore_turbo_boost(state)
            self.assertTrue(restored)
            self.assertEqual(turbo.read_text().strip(), "1")
            turbo.write_text("1", encoding="utf-8")
            state["turbo"]["applied"] = "0"
            with patch.object(MODULE, "INTEL_PSTATE_ROOT", root):
                self.assertFalse(MODULE.restore_turbo_boost(state))
            self.assertEqual(turbo.read_text().strip(), "1")


class MemoryTelemetryTests(unittest.TestCase):
    def test_parses_configured_memory_speed_as_read_only_telemetry(self):
        output = """Memory Device
    Size: 16384 MB
    Speed: 6400 MT/s
    Configured Memory Speed: 6000 MT/s
"""
        self.assertEqual(MODULE.parse_memory_speed(output), 6000)

    def test_memory_speed_is_unknown_when_dmi_has_no_configured_rate(self):
        self.assertIsNone(MODULE.parse_memory_speed("Memory Device\\nSize: 16384 MB\\n"))


class RecoveryAndWatchdogTests(unittest.TestCase):
    def test_systemd_notify_is_a_noop_outside_a_systemd_notify_service(self):
        with patch.dict(MODULE.os.environ, {}, clear=True):
            self.assertFalse(MODULE.systemd_notify("READY=1"))

    def test_recovery_restores_owned_runtime_changes_and_takes_a_fresh_snapshot(self):
        with patch.object(MODULE, "restore_settings", return_value=["restored"]) as restore, \
             patch.object(MODULE, "snapshot_settings", return_value={"policies": {}}) as snapshot:
            messages = MODULE.recover_runtime_state()
        restore.assert_called_once()
        snapshot.assert_called_once_with(force=True)
        self.assertEqual(messages, ["restored"])




class InterruptAffinityTests(unittest.TestCase):
    def make_irq_tree(self, root, irq, affinity, effective=None):
        irq_dir = root / str(irq)
        irq_dir.mkdir(parents=True)
        (irq_dir / "smp_affinity_list").write_text(affinity, encoding="utf-8")
        (irq_dir / "effective_affinity_list").write_text(
            effective if effective is not None else affinity, encoding="utf-8"
        )

    def test_inventory_classifies_audio_gpu_network_and_usb_interrupts(self):
        interrupts = """           CPU0       CPU1       CPU2       CPU3
  42:        100          0          0          0 IR-PCI-MSI 0000:00:1f.3 snd_hda_intel
  43:          0          0         80          0 IR-PCI-MSI 0000:01:00.0 i915
  44:          0         50          0          0 IR-PCI-MSI 0000:02:00.0 enp2s0
  45:          0          0          0         25 IR-PCI-MSI 0000:00:14.0 xhci_hcd
"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_irq_tree(root, 42, "0")
            self.make_irq_tree(root, 43, "2")
            self.make_irq_tree(root, 44, "1")
            self.make_irq_tree(root, 45, "3")
            with patch.object(MODULE, "SYS_IRQ_ROOT", root / "sys"):
                inventory = MODULE.read_irq_inventory(interrupts, root)
        self.assertEqual(
            {item["irq"]: item["category"] for item in inventory},
            {"42": "audio", "43": "gpu", "44": "network", "45": "usb"},
        )
        self.assertTrue(all(item["writable"] for item in inventory))

    def test_irq_plan_is_empty_for_unclassified_and_per_cpu_interrupts(self):
        interrupts = """           CPU0       CPU1
  0:          1          2    IO-APIC   2-edge      timer
  1:          3          4    IO-APIC   1-edge      i8042
"""
        with tempfile.TemporaryDirectory() as temporary:
            inventory = MODULE.read_irq_inventory(interrupts, Path(temporary))
        self.assertEqual(inventory, [])

    def test_irq_apply_refuses_to_compete_with_irqbalance(self):
        with patch.object(MODULE.os, "geteuid", return_value=0), \
             patch.object(MODULE, "irqbalance_active", return_value=True):
            result = MODULE.apply_irq_affinity(
                {"online_cpus": [0, 1], "performance_cpus": [0, 1], "primary_cpus": [0, 1]},
                "latency",
            )
        self.assertFalse(result["applied"])
        self.assertIn("irqbalance", result["message"])

    def test_irq_apply_saves_original_and_applies_latency_affinity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            irq_root = root / "proc-irq"
            self.make_irq_tree(irq_root, 42, "0-3")
            state_file = root / "state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": [], "irq_affinity": []}',
                encoding="utf-8",
            )
            inventory = [{
                "irq": "42", "category": "audio", "description": "snd_hda_intel",
                "affinity": "0-3", "writable": True, "managed": False,
                "path": str(irq_root / "42" / "smp_affinity_list"),
            }]
            topology = {
                "online_cpus": [0, 1, 2, 3],
                "primary_cpus": [0, 1],
                "performance_cpus": [0, 1],
            }
            with patch.object(MODULE, "PROC_IRQ_ROOT", irq_root), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE.os, "geteuid", return_value=0), \
                 patch.object(MODULE, "irqbalance_active", return_value=False):
                result = MODULE.apply_irq_affinity(topology, "latency", inventory)
                applied_value = (irq_root / "42" / "smp_affinity_list").read_text().strip()
                saved = __import__("json").loads(state_file.read_text())
                restored = MODULE.restore_irq_affinity(saved)
            self.assertTrue(result["applied"])
            self.assertEqual(applied_value, "0")
            self.assertEqual(saved["irq_affinity"][0]["original"], "0-3")
            self.assertEqual(restored["restored"], 1)
            self.assertEqual((irq_root / "42" / "smp_affinity_list").read_text().strip(), "0-3")

    def test_irq_affinity_restore_only_reverts_unchanged_flash_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_irq_tree(root, 42, "0")
            state = {
                "irq_affinity": [{
                    "irq": "42", "path": str(root / "42" / "smp_affinity_list"),
                    "original": "1", "applied": "0",
                }]
            }
            with patch.object(MODULE, "PROC_IRQ_ROOT", root):
                restored = MODULE.restore_irq_affinity(state)
            self.assertEqual(restored["restored"], 1)
            self.assertEqual((root / "42" / "smp_affinity_list").read_text().strip(), "1")
            state["irq_affinity"][0]["applied"] = "0"
            (root / "42" / "smp_affinity_list").write_text("2")
            with patch.object(MODULE, "PROC_IRQ_ROOT", root):
                restored = MODULE.restore_irq_affinity(state)
            self.assertEqual(restored["restored"], 0)
            self.assertEqual((root / "42" / "smp_affinity_list").read_text(), "2")


class ProcessInspectorTests(unittest.TestCase):
    def test_process_profile_applies_background_nice_and_efficiency_cpu_mask(self):
        topology = {
            "architecture": "hybrid", "online_cpus": [0, 1, 2, 3],
            "performance_cpus": [0, 1], "efficiency_cpus": [2, 3],
            "low_power_efficiency_cpus": [], "primary_cpus": [0, 1],
            "physical_core_count": 4, "logical_cpu_count": 4, "smt_enabled": False,
        }
        with patch.object(MODULE, "discover_cpu_topology", return_value=topology), \
             patch.object(MODULE.os, "geteuid", return_value=1000), \
             patch.object(MODULE.os, "sched_getaffinity", return_value={0, 1, 2, 3}), \
             patch.object(MODULE.os, "sched_setaffinity") as set_affinity, \
             patch.object(MODULE, "reserved_io_cpus", return_value=set()), \
             patch.object(MODULE.os, "setpriority") as set_priority, \
             patch.object(MODULE.os, "execvp", side_effect=FileNotFoundError):
            result = MODULE.run_with_cpu_profile("background", ["missing-app"])
        self.assertEqual(result, 127)
        set_affinity.assert_called_once_with(0, {2, 3})
        set_priority.assert_called_once_with(MODULE.os.PRIO_PROCESS, 0, 5)


class IntegratedHardwareSchedulerTests(unittest.TestCase):
    def test_scheduler_wrapper_executes_the_installed_hardware_scheduler(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / "flash-hardware-scheduler"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o755)
            completed = SimpleNamespace(returncode=0)
            with patch.object(MODULE, "HARDWARE_SCHEDULER_BIN", executable), \
                 patch.object(MODULE.subprocess, "run", return_value=completed) as runner:
                result = MODULE.run_hardware_scheduler(["system", "status"])
            self.assertEqual(result, 0)
            self.assertEqual(
                runner.call_args.args[0],
                [str(executable), "system", "status"],
            )

    def test_scheduler_wrapper_reports_missing_integrated_binary(self):
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "missing-scheduler"
            with patch.object(MODULE, "HARDWARE_SCHEDULER_BIN", missing):
                self.assertEqual(MODULE.run_hardware_scheduler(["hardware"]), 127)


if __name__ == "__main__":
    unittest.main()
