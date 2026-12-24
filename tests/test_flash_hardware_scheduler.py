import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-hardware-scheduler.py"
SPEC = importlib.util.spec_from_file_location("flash_hardware_scheduler", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class HardwareSchedulerTests(unittest.TestCase):
    def test_intel_isa_amx_detection(self):
        info = MODULE.parse_cpu_info(
            "vendor_id : GenuineIntel\nmodel name : Intel test\nflags : avx2 avx512f amx_tile\n",
            "x86_64",
        )
        self.assertEqual(info["family"], "intel-x86")
        self.assertEqual(info["vector_tier"], "avx512")
        self.assertEqual(info["matrix_engine"], "intel-amx")

    def test_kernel_reported_isa_flags_are_preserved_losslessly(self):
        info = MODULE.parse_cpu_info(
            "vendor_id : GenuineIntel\nmodel name : Test\nflags : avx10_1 avx512bw amx_fp16 new_future_flag\n",
            "x86_64",
        )
        self.assertIn("new_future_flag", info["kernel_reported_flags"])
        self.assertIn("avx512bw", info["instruction_features"])
        self.assertEqual(info["vector_tier"], "avx10.1")

    def test_amd_cpu_is_classified_without_guessing_isa(self):
        info = MODULE.parse_cpu_info("vendor_id : AuthenticAMD\nmodel name : AMD test\n", "x86_64")
        self.assertEqual(info["family"], "amd-x86")
        self.assertEqual(info["instruction_features"], [])

    def test_kernel_capacity_discovers_hybrid_cores(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "online").write_text("0-3")
            for cpu, capacity in enumerate((1024, 1024, 512, 512)):
                path = root / f"cpu{cpu}"
                (path / "topology").mkdir(parents=True)
                (path / "cpu_capacity").write_text(str(capacity))
                (path / "topology/thread_siblings_list").write_text(str(cpu))
            data = MODULE.discover_cpu_topology(root, root / "types")
        self.assertEqual(data["architecture"], "hybrid")
        self.assertEqual(data["performance_cpus"], [0, 1])
        self.assertEqual(data["efficiency_cpus"], [2, 3])

    def test_amd_preferred_core_rank_parser_and_selector(self):
        self.assertEqual(MODULE.parse_amd_prefcore_ranking("0:255 1:190 CPU 2=120"), {0: 255, 1: 190, 2: 120})
        topology = {"online_cpus": [0, 1, 2, 3], "architecture": "homogeneous",
                    "sibling_groups": {"0": [0], "1": [1], "2": [2], "3": [3]}}
        self.assertEqual(MODULE.select_cpus(topology, "interactive", {0: 255, 1: 190, 2: 120, 3: 80}), {0})

    def test_profile_selection_and_cpuset_boundary(self):
        topology = {"online_cpus": [0, 1, 2, 3], "architecture": "hybrid",
                    "performance_cpus": [0, 1], "efficiency_cpus": [2, 3]}
        self.assertEqual(MODULE.select_cpus(topology, "interactive"), {0, 1})
        self.assertEqual(MODULE.select_cpus(topology, "background"), {2, 3})
        self.assertEqual(MODULE.build_plan({"topology": topology}, "compute", {1, 2})["cpus"], [1, 2])

    def test_accelerator_classifier_detects_intel_amd_and_coral(self):
        self.assertEqual(MODULE.classify_accelerator("intel_vpu"), "intel-npu")
        self.assertEqual(MODULE.classify_accelerator("intel_gna"), "intel-gna")
        self.assertEqual(MODULE.classify_accelerator("amdxdna"), "amd-npu")
        self.assertEqual(MODULE.classify_accelerator("apex"), "google-coral-edgetpu")

    def test_thread_hints_preserve_existing_environment(self):
        env = MODULE.build_workload_environment(
            {"cpu": {"vendor": "AuthenticAMD", "family": "amd-x86", "instruction_features": ["avx2"],
                     "kernel_reported_flags": ["avx2", "future_flag"]},
             "accelerators": [{"kind": "amd-npu"}]},
            "ai", 16, {"OMP_NUM_THREADS": "4"},
        )
        self.assertEqual(env["OMP_NUM_THREADS"], "4")
        self.assertEqual(env["FLASH_ACCELERATOR_KINDS"], "amd-npu")
        self.assertEqual(env["FLASH_CPU_KERNEL_FLAGS"], "avx2,future_flag")

    def test_idle_uses_sched_idle_not_realtime(self):
        policy = MODULE.profile_policy("idle")
        self.assertEqual(policy["scheduling_class"], "SCHED_IDLE")
        self.assertFalse(policy["realtime_scheduler"])
        self.assertFalse(MODULE.discover_idle_report(Path("/nonexistent"))["is_user_tunable_process"])

    def test_uclamp_bounds_validation(self):
        with self.assertRaises(ValueError):
            MODULE.make_sched_attr(800, 200)
        with self.assertRaises(ValueError):
            MODULE.make_sched_attr(1025, None)
        self.assertEqual(MODULE.make_sched_attr(300, 900).sched_util_min, 300)
        self.assertEqual(MODULE.SCHED_FLAG_UTIL_CLAMP_MIN, 1 << 5)
        self.assertEqual(MODULE.SCHED_FLAG_UTIL_CLAMP_MAX, 1 << 6)
        both = MODULE.make_sched_attr(300, 900)
        self.assertEqual(both.sched_flags, (1 << 5) | (1 << 6))

    def test_proc_stat_idle_irq_and_softirq_percentages(self):
        old = {"cpu": {"user": 10, "nice": 0, "system": 5, "idle": 80, "iowait": 0, "irq": 2, "softirq": 3, "steal": 0},
               "cpu0": {"user": 10, "nice": 0, "system": 5, "idle": 80, "iowait": 0, "irq": 2, "softirq": 3, "steal": 0}}
        new = {"cpu": {"user": 20, "nice": 0, "system": 10, "idle": 160, "iowait": 0, "irq": 4, "softirq": 6, "steal": 0},
               "cpu0": {"user": 20, "nice": 0, "system": 10, "idle": 160, "iowait": 0, "irq": 4, "softirq": 6, "steal": 0}}
        data = MODULE.calculate_cpu_time_percentages(old, new)
        self.assertEqual(data["cpus"][0]["idle_percent"], 80.0)
        self.assertEqual(data["cpus"][0]["irq_percent"], 2.0)
        self.assertEqual(data["cpus"][0]["softirq_percent"], 3.0)
        self.assertEqual(data["cpus"][0]["system_percent"], 5.0)
        self.assertEqual(data["aggregate"]["system_percent"], 5.0)

    def test_irqbalance_blocks_affinity_planning(self):
        data = MODULE.build_irq_affinity_plan(
            {"entries": []}, Path("/irq"), {"online_cpus": [0]}, irqbalance_active=True
        )
        self.assertEqual(data["status"], "managed-by-irqbalance")
        self.assertFalse(data["apply_allowed"])

    def test_irq_plan_prefers_device_local_numa_cpu(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            irq = root / "irq" / "40"
            irq.mkdir(parents=True)
            (irq / "smp_affinity_list").write_text("0-3")
            (irq / "node").write_text("1")
            node = root / "node" / "node1"
            node.mkdir(parents=True)
            (node / "cpulist").write_text("2-3")
            data = MODULE.build_irq_affinity_plan(
                {"entries": [{"irq": "40", "description": "test"}]}, root / "irq",
                {"online_cpus": [0, 1, 2, 3], "primary_cpus": [0, 1, 2, 3]}, root / "node",
            )
        self.assertIn(data["items"][0]["desired"], {"2", "3"})

    def test_irq_apply_and_restore_only_restore_flash_owned_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            endpoint = root / "irq" / "40" / "smp_affinity_list"
            endpoint.parent.mkdir(parents=True)
            endpoint.write_text("0-3")
            state = root / "state.json"
            plan = {"status": "planned", "apply_allowed": True,
                    "items": [{"irq": 40, "original": "0-3", "desired": "1"}]}
            with patch.object(MODULE.os, "geteuid", return_value=0):
                result = MODULE.apply_irq_affinity_plan(plan, root / "irq", state, irqbalance_active=False)
                self.assertEqual(endpoint.read_text().strip(), "1")
                restored = MODULE.restore_irq_affinity(root / "irq", state)
            self.assertTrue(result["ok"])
            self.assertTrue(restored["ok"])
            self.assertEqual(endpoint.read_text().strip(), "0-3")

    def test_irq_restore_preserves_new_admin_value(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            endpoint = root / "irq" / "40" / "smp_affinity_list"
            endpoint.parent.mkdir(parents=True)
            endpoint.write_text("2")
            state = root / "state.json"
            state.write_text(json.dumps({"marker": MODULE.IRQ_STATE_MARKER,
                "entries": [{"irq": 40, "path": str(endpoint), "original": "0-3", "applied": "1"}]}))
            with patch.object(MODULE.os, "geteuid", return_value=0):
                MODULE.restore_irq_affinity(root / "irq", state)
            self.assertEqual(endpoint.read_text().strip(), "2")

    def test_dwm_tuner_only_changes_current_uid_dwm_threads(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            proc = root / "123"
            (proc / "task" / "123").mkdir(parents=True)
            (proc / "comm").write_text("dwm")
            (proc / "status").write_text("Name:\tdwm\nUid:\t1000\t1000\t1000\t1000\n")
            hardware = {"topology": {"online_cpus": [0, 1, 2, 3], "architecture": "hybrid",
                "performance_cpus": [0, 1], "efficiency_cpus": [2, 3]}}
            changed = []
            result = MODULE.tune_dwm_processes(hardware, root, uid=1000,
                set_affinity=lambda tid, cpus: changed.append((tid, cpus)),
                get_affinity=lambda tid: {0, 1, 2, 3})
        self.assertEqual(result["pids"], [123])
        self.assertEqual(changed, [(123, {0, 1})])

    def test_dwm_tuner_ignores_other_uid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            proc = root / "123"
            (proc / "task" / "123").mkdir(parents=True)
            (proc / "comm").write_text("dwm")
            (proc / "status").write_text("Name:\tdwm\nUid:\t2000\t2000\t2000\t2000\n")
            hardware = {"topology": {"online_cpus": [0, 1], "architecture": "hybrid",
                "performance_cpus": [0], "efficiency_cpus": [1]}}
            result = MODULE.tune_dwm_processes(hardware, root, uid=1000,
                set_affinity=lambda *_: self.fail("other UID must not be changed"),
                get_affinity=lambda tid: {0, 1})
        self.assertEqual(result["pids"], [])


class AdditionalSchedulerRegressionTests(unittest.TestCase):
    def test_aggregate_idle_uses_kernel_total_row(self):
        before = {
            "cpu": {"user": 0, "nice": 0, "system": 0, "idle": 0, "iowait": 0, "irq": 0, "softirq": 0, "steal": 0},
            "cpu0": {"user": 0, "nice": 0, "system": 0, "idle": 0, "iowait": 0, "irq": 0, "softirq": 0, "steal": 0},
        }
        after = {
            "cpu": {"user": 80, "nice": 0, "system": 0, "idle": 20, "iowait": 0, "irq": 0, "softirq": 0, "steal": 0},
            "cpu0": {"user": 90, "nice": 0, "system": 0, "idle": 10, "iowait": 0, "irq": 0, "softirq": 0, "steal": 0},
        }
        report = MODULE.calculate_cpu_time_percentages(before, after)
        self.assertEqual(report["aggregate"]["idle_percent"], 20.0)
        self.assertEqual(report["aggregate"]["kernel_total_row"]["idle_percent"], 20.0)

    def test_reapplying_irq_affinity_preserves_original_pre_flash_mask(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            irq_root = root / "irq"
            affinity = irq_root / "40" / "smp_affinity_list"
            affinity.parent.mkdir(parents=True)
            affinity.write_text("0-3")
            state_file = root / "state.json"
            first = {"status": "planned", "apply_allowed": True, "items": [
                {"irq": 40, "original": "0-3", "desired": "1"}
            ]}
            second = {"status": "planned", "apply_allowed": True, "items": [
                {"irq": 40, "original": "1", "desired": "2"}
            ]}
            with patch.object(MODULE.os, "geteuid", return_value=0):
                MODULE.apply_irq_affinity_plan(first, irq_root, state_file, False)
                MODULE.apply_irq_affinity_plan(second, irq_root, state_file, False)
                restored = MODULE.restore_irq_affinity(irq_root, state_file)
            self.assertTrue(restored["ok"])
            self.assertEqual(affinity.read_text().strip(), "0-3")





class IntelGnaDiscoveryTests(unittest.TestCase):
    def test_detects_intel_gna_only_when_driver_is_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            accel = root / "accel"
            accel.mkdir()
            pci = root / "pci"
            pci.mkdir()
            device = pci / "0000:00:08.0"
            device.mkdir()
            (device / "vendor").write_text("0x8086", encoding="utf-8")
            (device / "device").write_text("0x1234", encoding="utf-8")
            drivers = root / "drivers" / "intel_gna"
            drivers.mkdir(parents=True)
            (device / "driver").symlink_to(drivers)
            dev = root / "dev"
            dev.mkdir()
            node = dev / "intel_gna0"
            node.write_text("", encoding="utf-8")
            found = MODULE.discover_accelerators(
                accel, dev, lambda _name: None, pci,
            )
        gna = next(item for item in found if item["kind"] == "intel-gna")
        self.assertEqual(gna["driver"], "intel_gna")
        self.assertEqual(gna["vendor_id"], "0x8086")
        self.assertEqual(gna["device_node"], str(node))
        self.assertEqual(gna["scheduler_control"], "OpenVINO-or-GNA-runtime-managed")


class SystemActivityTelemetryTests(unittest.TestCase):
    def test_classifies_kernel_irq_softirq_and_worker_threads(self):
        self.assertEqual(MODULE.classify_kernel_thread("ksoftirqd/3"), "softirq")
        self.assertEqual(MODULE.classify_kernel_thread("irq/42-nvme0q1"), "threaded-irq")
        self.assertEqual(MODULE.classify_kernel_thread("kworker/u16:2"), "workqueue")
        self.assertEqual(MODULE.classify_kernel_thread("migration/1"), "cpu-migration")
        self.assertIsNone(MODULE.classify_kernel_thread("firefox"))

    def test_system_thread_inventory_requires_kernel_thread_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            kernel = root / "2"
            (kernel / "task" / "2").mkdir(parents=True)
            (kernel / "comm").write_text("ksoftirqd/0", encoding="utf-8")
            (kernel / "cmdline").write_bytes(b"")
            user = root / "100"
            user.mkdir()
            (user / "comm").write_text("kworker-lookalike", encoding="utf-8")
            (user / "cmdline").write_text("/usr/bin/fake-worker", encoding="utf-8")
            result = MODULE.discover_kernel_threads(root)
        self.assertEqual(result["process_count"], 1)
        self.assertEqual(result["groups"], {"softirq": 1})
        self.assertEqual(result["threads"][0]["pid"], 2)

    def test_system_report_is_documented_as_read_only_and_windows_analogue(self):
        self.assertIn("System Interrupts", MODULE.discover_system_report.__doc__)
        args = MODULE.build_parser().parse_args(["system", "status", "--interval", "0.1"])
        self.assertEqual(args.action, "system")
        self.assertEqual(args.system_action, "status")


class CpuThreadAndHybridTopologyTests(unittest.TestCase):
    def make_topology_fixture(self, root):
        (root / "online").write_text("0-5", encoding="utf-8")
        groups = {
            0: ("0-1", 1024), 1: ("0-1", 1024),
            2: ("2-3", 1024), 3: ("2-3", 1024),
            4: ("4", 512), 5: ("5", 512),
        }
        for cpu, (siblings, capacity) in groups.items():
            cpu_path = root / f"cpu{cpu}"
            (cpu_path / "topology").mkdir(parents=True)
            (cpu_path / "cpu_capacity").write_text(str(capacity), encoding="utf-8")
            (cpu_path / "topology" / "thread_siblings_list").write_text(
                siblings, encoding="utf-8"
            )
        return root

    def test_topology_reports_physical_cores_smt_and_p_e_core_groups(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_topology_fixture(root)
            smt = root / "smt"
            smt.mkdir()
            (smt / "active").write_text("1", encoding="utf-8")
            (smt / "control").write_text("on", encoding="utf-8")
            topology = MODULE.discover_cpu_topology(root, root / "types", smt)
        self.assertEqual(topology["logical_cpu_count"], 6)
        self.assertEqual(topology["physical_core_count"], 4)
        self.assertTrue(topology["smt"]["supported"])
        self.assertTrue(topology["smt"]["active"])
        self.assertEqual(topology["smt"]["control"], "on")
        self.assertEqual(topology["performance_cpus"], [0, 1, 2, 3])
        self.assertEqual(topology["efficiency_cpus"], [4, 5])
        self.assertEqual(
            [item["logical_cpus"] for item in topology["core_groups"]],
            [[0, 1], [2, 3], [4], [5]],
        )
        self.assertEqual(
            [item["core_class"] for item in topology["core_groups"]],
            ["performance", "performance", "efficiency", "efficiency"],
        )

    def test_auto_smt_mode_uses_physical_p_cores_for_interactive_and_all_threads_for_compute(self):
        topology = {
            "architecture": "hybrid",
            "online_cpus": [0, 1, 2, 3, 4, 5],
            "performance_cpus": [0, 1, 2, 3],
            "efficiency_cpus": [4, 5],
            "sibling_groups": {
                "0": [0, 1], "1": [0, 1], "2": [2, 3], "3": [2, 3],
                "4": [4], "5": [5],
            },
        }
        self.assertEqual(
            MODULE.select_cpus(topology, "interactive", smt_mode="auto"),
            {0, 2},
        )
        self.assertEqual(
            MODULE.select_cpus(topology, "compute", smt_mode="auto"),
            {0, 1, 2, 3, 4, 5},
        )

    def test_explicit_cluster_smt_and_thread_cap_are_combined(self):
        topology = {
            "architecture": "hybrid",
            "online_cpus": [0, 1, 2, 3, 4, 5],
            "performance_cpus": [0, 1, 2, 3],
            "efficiency_cpus": [4, 5],
            "sibling_groups": {
                "0": [0, 1], "1": [0, 1], "2": [2, 3], "3": [2, 3],
                "4": [4], "5": [5],
            },
        }
        plan = MODULE.build_plan(
            {"topology": topology}, "compute", {0, 1, 2, 3, 4, 5},
            cluster="performance", smt_mode="on", threads=3,
        )
        self.assertEqual(plan["cpus"], [0, 1, 2])
        self.assertEqual(plan["cluster"], "performance")
        self.assertEqual(plan["smt_mode"], "on")
        self.assertEqual(plan["threads_effective"], 3)
        with self.assertRaises(ValueError):
            MODULE.select_cpus(topology, "compute", threads=0)

    def test_thread_affinity_assignment_supports_shared_and_spread_strategies(self):
        shared = MODULE.build_thread_affinity_assignments([101, 102], [2, 4], "shared")
        spread = MODULE.build_thread_affinity_assignments([101, 102, 103], [2, 4], "spread")
        self.assertEqual(shared, {101: [2, 4], 102: [2, 4]})
        self.assertEqual(spread, {101: [2], 102: [4], 103: [2]})
        with self.assertRaises(ValueError):
            MODULE.build_thread_affinity_assignments([1], [0], "invalid")

    def test_hybrid_topology_simulator_is_explicitly_non_operational(self):
        result = MODULE.simulate_hybrid_topology(p_cores=2, e_cores=2, p_smt_threads=2)
        topology = result["topology"]
        self.assertTrue(result["simulation_only"])
        self.assertEqual(topology["physical_core_count"], 4)
        self.assertEqual(topology["logical_cpu_count"], 6)
        self.assertEqual(topology["performance_cpus"], [0, 1, 2, 3])
        self.assertEqual(topology["efficiency_cpus"], [4, 5])
        self.assertIn("does not alter", result["warning"])

    def test_process_thread_inspection_reports_thread_names_and_affinity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / "2345"
            (process / "task" / "2345").mkdir(parents=True)
            (process / "task" / "2346").mkdir()
            (process / "status").write_text("Name:\tworker\nUid:\t1000\t1000\t1000\t1000\n", encoding="utf-8")
            (process / "task" / "2345" / "comm").write_text("worker-main", encoding="utf-8")
            (process / "task" / "2346" / "comm").write_text("worker-pool", encoding="utf-8")
            report = MODULE.inspect_process_threads(
                2345, root, get_affinity=lambda tid: {0, 2} if tid == 2345 else {1, 3}
            )
        self.assertEqual(report["thread_count"], 2)
        self.assertEqual([item["tid"] for item in report["threads"]], [2345, 2346])
        self.assertEqual(report["threads"][0]["allowed_cpus"], [0, 2])
        self.assertEqual(report["threads"][1]["name"], "worker-pool")




    def test_thread_tuner_spreads_only_the_target_users_threads(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / "2345"
            (process / "task" / "2345").mkdir(parents=True)
            (process / "task" / "2346").mkdir()
            (process / "status").write_text(
                "Name:\tworker\nUid:\t1000\t1000\t1000\t1000\n",
                encoding="utf-8",
            )
            (process / "cmdline").write_bytes(b"/usr/bin/worker\\x00")
            (process / "task" / "2345" / "comm").write_text("worker-main", encoding="utf-8")
            (process / "task" / "2346" / "comm").write_text("worker-pool", encoding="utf-8")
            hardware = {"topology": {
                "architecture": "hybrid",
                "online_cpus": [0, 1, 2, 3],
                "performance_cpus": [0, 1],
                "efficiency_cpus": [2, 3],
                "sibling_groups": {"0": [0], "1": [1], "2": [2], "3": [3]},
            }}
            changed = []
            result = MODULE.tune_process_threads(
                2345, profile="compute", cluster="performance", smt_mode="on",
                strategy="spread", hardware=hardware, proc_root=root,
                get_affinity=lambda _tid: {0, 1, 2, 3},
                set_affinity=lambda tid, cpus: changed.append((tid, cpus)),
                caller_uid=1000, effective_uid=1000,
            )
        self.assertTrue(result["ok"])
        self.assertEqual(changed, [(2345, {0}), (2346, {1})])

    def test_thread_tuner_refuses_other_users_processes_without_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / "3456"
            (process / "task" / "3456").mkdir(parents=True)
            (process / "status").write_text(
                "Name:\tworker\nUid:\t2000\t2000\t2000\t2000\n",
                encoding="utf-8",
            )
            (process / "cmdline").write_bytes(b"/usr/bin/worker\\x00")
            with self.assertRaises(PermissionError):
                MODULE.tune_process_threads(
                    3456, proc_root=root, caller_uid=1000, effective_uid=1000,
                    hardware={"topology": {"online_cpus": [0]}},
                    get_affinity=lambda _tid: {0},
                    set_affinity=lambda *_: self.fail("must not tune another user's process"),
                )


    def test_explicit_thread_cap_overrides_inherited_openmp_and_blas_hints(self):
        env = MODULE.build_workload_environment(
            {"cpu": {}, "accelerators": []},
            "compute",
            2,
            {"OMP_NUM_THREADS": "8", "MKL_NUM_THREADS": "6"},
            force_thread_hints=True,
        )
        self.assertEqual(env["OMP_NUM_THREADS"], "2")
        self.assertEqual(env["MKL_NUM_THREADS"], "2")
        preserved = MODULE.build_workload_environment(
            {"cpu": {}, "accelerators": []},
            "compute",
            2,
            {"OMP_NUM_THREADS": "8"},
        )
        self.assertEqual(preserved["OMP_NUM_THREADS"], "8")


    def test_parser_exposes_smt_cluster_thread_and_thread_inspection_controls(self):
        parser = MODULE.build_parser()
        plan = parser.parse_args([
            "plan", "--profile", "compute", "--cluster", "performance",
            "--smt-mode", "off", "--threads", "4",
        ])
        self.assertEqual((plan.cluster, plan.smt_mode, plan.threads), ("performance", "off", 4))
        thread_tune = parser.parse_args([
            "threads", "tune", "--pid", "1234", "--strategy", "spread",
            "--cluster", "efficiency", "--smt-mode", "on",
        ])
        self.assertEqual(thread_tune.thread_action, "tune")
        self.assertEqual(thread_tune.strategy, "spread")
        simulated = parser.parse_args(["simulate", "--p-cores", "4", "--e-cores", "6"])
        self.assertEqual((simulated.p_cores, simulated.e_cores), (4, 6))



class SchedulerNoiseManagementTests(unittest.TestCase):
    def make_proc_fixture(self, root, pid=2345, uid=1000, name="game", tids=(2345, 2346)):
        process = root / str(pid)
        process.mkdir(parents=True)
        (process / "status").write_text(
            f"Name:\t{name}\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n",
            encoding="utf-8",
        )
        (process / "comm").write_text(name, encoding="utf-8")
        (process / "cmdline").write_bytes(f"/usr/bin/{name}".encode() + b"\0")
        (process / "stat").write_text(
            f"{pid} ({name}) S " + " ".join(["0"] * 18 + ["777"]) + "\n",
            encoding="utf-8",
        )
        for tid in tids:
            task = process / "task" / str(tid)
            task.mkdir(parents=True)
            (task / "comm").write_text(name + "-thread", encoding="utf-8")
            (task / "stat").write_text(
                f"{tid} ({name}-thread) S " + " ".join(["0"] * 18 + [str(777 + tid)]) + "\n",
                encoding="utf-8",
            )
            (task / "timerslack_ns").write_text("50000\n", encoding="ascii")
        return process

    def test_foreground_and_background_profiles_choose_distinct_timer_slack(self):
        self.assertEqual(MODULE.timer_slack_target("game", "foreground"), 5000)
        self.assertEqual(MODULE.timer_slack_target("steam", "background"), 1000000)

    def test_audio_network_and_session_processes_are_protected(self):
        for name in ("pipewire", "wireplumber", "pulseaudio", "NetworkManager",
                     "wpa_supplicant", "Xorg", "Xwayland", "xfce4-panel",
                     "gnome-shell", "dwm", "discord", "firefox", "chromium"):
            with self.subTest(name=name):
                self.assertIsNone(MODULE.timer_slack_target(name, "background"))

    def test_timer_slack_target_rejects_unknown_role_and_invalid_range(self):
        with self.assertRaises(ValueError):
            MODULE.timer_slack_target("game", "unknown")
        with self.assertRaises(ValueError):
            MODULE.validate_timer_slack_ns(-1)
        with self.assertRaises(ValueError):
            MODULE.validate_timer_slack_ns(10**12)

    def test_xprop_active_window_pid_parser_handles_valid_and_missing_window(self):
        pid = MODULE.parse_xprop_active_window_pid(
            "_NET_ACTIVE_WINDOW(WINDOW): window id # 0x3e00007",
            "_NET_WM_PID(CARDINAL) = 4567",
        )
        self.assertEqual(pid, 4567)
        self.assertIsNone(MODULE.parse_xprop_active_window_pid(
            "_NET_ACTIVE_WINDOW(WINDOW): window id # 0x0", ""
        ))

    def test_apply_and_restore_timer_slack_for_all_threads(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_fixture(root)
            state = Path(temporary) / "noise-state.json"
            applied = MODULE.apply_process_timer_slack(
                2345, "background", proc_root=root, state_file=state,
                caller_uid=1000, effective_uid=1000,
            )
            self.assertEqual(applied["applied"], 2)
            self.assertEqual(
                (root / "2345/task/2345/timerslack_ns").read_text().strip(),
                "1000000",
            )
            restored = MODULE.restore_process_timer_slack(
                state_file=state, proc_root=root, caller_uid=1000,
            )
            self.assertEqual(restored["restored"], 2)
            self.assertEqual(
                (root / "2345/task/2345/timerslack_ns").read_text().strip(),
                "50000",
            )

    def test_timer_slack_restore_preserves_external_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_fixture(root, tids=(2345,))
            state = Path(temporary) / "noise-state.json"
            MODULE.apply_process_timer_slack(
                2345, "background", proc_root=root, state_file=state,
                caller_uid=1000, effective_uid=1000,
            )
            timer = root / "2345/task/2345/timerslack_ns"
            timer.write_text("25000\n", encoding="ascii")
            restored = MODULE.restore_process_timer_slack(
                state_file=state, proc_root=root, caller_uid=1000,
            )
            self.assertEqual(restored["conflicts"], 1)
            self.assertEqual(timer.read_text().strip(), "25000")

    def test_timer_slack_tuning_refuses_audio_and_foreign_processes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_fixture(root, uid=1000, name="pipewire", tids=(2345,))
            with self.assertRaises(PermissionError):
                MODULE.apply_process_timer_slack(
                    2345, "background", proc_root=root,
                    state_file=Path(temporary) / "state.json",
                    caller_uid=2000, effective_uid=2000,
                )
            with self.assertRaises(ValueError):
                MODULE.apply_process_timer_slack(
                    2345, "background", proc_root=root,
                    state_file=Path(temporary) / "state.json",
                    caller_uid=1000, effective_uid=1000,
                )

    def test_noise_cycle_skips_when_active_window_is_not_current_users_process(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_fixture(root, tids=(2345,))
            state = Path(temporary) / "noise-state.json"
            result = MODULE.apply_scheduler_noise_cycle(
                9876, proc_root=root, state_file=state, uid=1000
            )
            timer = root / "2345/task/2345/timerslack_ns"
            self.assertFalse(result["ok"])
            self.assertEqual(result["managed_processes"], 0)
            self.assertIn("not a live process owned", result["reason"])
            self.assertEqual(timer.read_text(encoding="ascii").strip(), "50000")
            self.assertFalse(state.exists())

    def test_noise_daemon_parser_has_interval_and_command(self):
        args = MODULE.build_parser().parse_args(["noise", "daemon", "--interval", "3"])
        self.assertEqual(args.action, "noise")
        self.assertEqual(args.noise_action, "daemon")
        self.assertEqual(args.interval, 3)





class Windows11SchedulerPolicyTests(unittest.TestCase):
    def make_hardware(self, hybrid=True):
        topology = {
            "architecture": "hybrid" if hybrid else "homogeneous-or-unclassified",
            "online_cpus": list(range(8)),
            "performance_cpus": [0, 1],
            "efficiency_cpus": [2, 3, 4, 5, 6, 7] if hybrid else [],
            "low_power_efficiency_cpus": [],
            "sibling_groups": {str(cpu): [cpu] for cpu in range(8)},
        }
        return {
            "cpu": {"vendor": "GenuineIntel", "kernel_reported_flags": ["hfi"]},
            "topology": topology,
            "amd_preferred_core_rankings": {},
            "kernel_scheduler": {"intel_itmt": "1"},
            "accelerators": [],
        }

    def test_windows11_high_and_game_qos_use_kernel_performance_class(self):
        hardware = self.make_hardware()
        foreground = MODULE.build_windows11_plan(hardware, "high", range(8))
        game = MODULE.build_windows11_plan(hardware, "game", range(8))
        self.assertEqual(foreground["cpus"], [0, 1])
        self.assertEqual(game["cpus"], [0, 1])
        self.assertEqual(foreground["windows_qos"], "High")
        self.assertEqual(game["role"], "game")
        self.assertGreater(game["uclamp"]["min"], 0)
        self.assertFalse(game["realtime"])

    def test_windows11_medium_preserves_normal_kernel_balancing(self):
        plan = MODULE.build_windows11_plan(self.make_hardware(), "medium", range(8))
        self.assertEqual(plan["cpus"], list(range(8)))
        self.assertEqual(plan["windows_qos"], "Medium")
        self.assertIsNone(plan["uclamp"]["min"])
        self.assertIsNone(plan["uclamp"]["max"])

    def test_windows11_low_and_utility_prefer_efficiency_and_cap_hints(self):
        hardware = self.make_hardware()
        low = MODULE.build_windows11_plan(hardware, "low", range(8))
        utility = MODULE.build_windows11_plan(hardware, "utility", range(8))
        self.assertEqual(low["cpus"], [2, 3, 4, 5, 6, 7])
        self.assertEqual(low["uclamp"]["max"], 512)
        self.assertEqual(utility["uclamp"]["max"], 256)
        self.assertEqual(utility["nice"], 10)

    def test_windows11_homogeneous_cpu_falls_back_without_fabricated_efficiency_cores(self):
        plan = MODULE.build_windows11_plan(self.make_hardware(False), "low", range(8))
        self.assertEqual(plan["cpus"], list(range(8)))
        self.assertEqual(plan["cluster"], "all")
        self.assertEqual(plan["uclamp"]["max"], 512)

    def test_windows11_amd_preferred_core_is_used_when_no_hybrid_cluster_exists(self):
        hardware = self.make_hardware(False)
        hardware["cpu"] = {"vendor": "AuthenticAMD", "kernel_reported_flags": []}
        hardware["amd_preferred_core_rankings"] = {str(cpu): 100 - cpu for cpu in range(8)}
        plan = MODULE.build_windows11_plan(hardware, "high", range(8))
        self.assertEqual(plan["cluster"], "preferred")
        self.assertTrue(set(plan["cpus"]).issubset({0, 1}))

    def test_windows11_status_reports_hardware_feedback_without_claiming_unexposed_support(self):
        status = MODULE.windows11_scheduler_status(self.make_hardware())
        self.assertTrue(status["intel_hfi_cpu_feature"])
        self.assertEqual(status["intel_itmt"], "1")
        self.assertEqual(status["scheduler_owner"], "Linux kernel")
        no_hfi = self.make_hardware()
        no_hfi["cpu"]["kernel_reported_flags"] = []
        self.assertFalse(MODULE.windows11_scheduler_status(no_hfi)["intel_hfi_cpu_feature"])

    def test_windows11_cli_exposes_status_plan_and_run_roles(self):
        parser = MODULE.build_parser()
        status = parser.parse_args(["windows11", "status"])
        plan = parser.parse_args(["windows11", "plan", "--role", "game"])
        run = parser.parse_args(["windows11", "run", "--role", "utility", "--", "true"])
        self.assertEqual(status.windows11_action, "status")
        self.assertEqual(plan.role, "game")
        self.assertEqual(run.role, "utility")
        self.assertEqual(run.command[-1], "true")


if __name__ == "__main__":
    unittest.main()
