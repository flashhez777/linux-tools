import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flash-kali-cpu-engine"))
import flash_cpu_engine as e


class FlashCpuEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sys = self.root / "sys"
        self.proc = self.root / "proc"
        self.state = self.root / "state.json"
        def w(p, v):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(v, encoding="utf-8")
        self.w = w
        w(self.proc / "cpuinfo", """processor : 0
vendor_id : GenuineIntel
model name : Intel Hybrid Fixture
flags : fpu hwp hwp_epp hfi avx2

processor : 1
vendor_id : GenuineIntel
model name : Intel Hybrid Fixture
flags : fpu hwp hwp_epp hfi avx2
""")
        w(self.sys / "devices/system/cpu/online", "0-1")
        w(self.sys / "devices/system/cpu/present", "0-1")
        for cpu, core, kind, cap in ((0, 0, "1", "1024"), (1, 1, "2", "512")):
            b = self.sys / f"devices/system/cpu/cpu{cpu}"
            w(b / "topology/core_id", str(core))
            w(b / "topology/physical_package_id", "0")
            w(b / "topology/die_id", "0")
            w(b / "topology/core_type", kind)
            w(b / "topology/thread_siblings_list", str(cpu))
            w(b / "cpu_capacity", cap)
        for i, cpu in ((0, "0"), (1, "1")):
            b = self.sys / f"devices/system/cpu/cpufreq/policy{i}"
            w(b / "related_cpus", cpu)
            w(b / "scaling_driver", "intel_pstate")
            w(b / "scaling_governor", "powersave")
            w(b / "scaling_available_governors", "performance powersave schedutil")
            w(b / "energy_performance_preference", "balance_power")
            w(b / "energy_performance_available_preferences", "default performance balance_performance balance_power power")
        w(self.sys / "devices/system/cpu/intel_pstate/status", "active")
        w(self.sys / "devices/system/cpu/intel_pstate/no_turbo", "0")
        w(self.sys / "devices/system/cpu/smt/control", "on")
        self.patch = patch.multiple(e, SYSFS=self.sys, PROC=self.proc, STATE=self.state)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_detect_hybrid_hwp_and_capacity_preferred_cpus(self):
        d = e.detect()
        self.assertTrue(d["hybrid"])
        self.assertTrue(d["features"]["intel_hwp"])
        self.assertTrue(d["features"]["intel_hwp_epp"])
        self.assertEqual([x["core_class"] for x in d["cpus"]], ["performance", "efficiency"])
        self.assertEqual(d["preferred_cpus"], [0])

    def test_turbo_inverse_mapping_and_restore(self):
        result = e.set_turbo(False)
        p = self.sys / "devices/system/cpu/intel_pstate/no_turbo"
        self.assertEqual(p.read_text().strip(), "1")
        self.assertEqual(result["state"], "disabled")
        e.restore()
        self.assertEqual(p.read_text().strip(), "0")

    def test_profile_sets_only_supported_governor_and_epp_and_restores(self):
        result = e.apply_profile("performance")
        self.assertEqual(result["changed"], 4)
        for i in (0, 1):
            b = self.sys / f"devices/system/cpu/cpufreq/policy{i}"
            self.assertEqual((b / "scaling_governor").read_text().strip(), "performance")
            self.assertEqual((b / "energy_performance_preference").read_text().strip(), "performance")
        e.restore()
        for i in (0, 1):
            b = self.sys / f"devices/system/cpu/cpufreq/policy{i}"
            self.assertEqual((b / "scaling_governor").read_text().strip(), "powersave")
            self.assertEqual((b / "energy_performance_preference").read_text().strip(), "balance_power")

    def test_smt_is_explicit_and_reversible(self):
        e.set_smt("off")
        p = self.sys / "devices/system/cpu/smt/control"
        self.assertEqual(p.read_text().strip(), "off")
        e.restore()
        self.assertEqual(p.read_text().strip(), "on")

    def test_performance_placement_uses_hybrid_core_type(self):
        self.assertEqual(e.placement_cpus("gaming"), [0])
        self.assertEqual(e.placement_cpus("efficiency"), [1])
        self.assertEqual(e.placement_cpus("throughput"), [0, 1])

    def test_state_snapshot_preserves_first_original_value(self):
        e.save({"first": "a"})
        e.save({"first": "b", "second": "c"})
        self.assertEqual(json.loads(self.state.read_text()), {"first": "a", "second": "c"})

    def test_boost_refuses_when_no_kernel_control_exists(self):
        (self.sys / "devices/system/cpu/intel_pstate/no_turbo").unlink()
        with self.assertRaises(RuntimeError):
            e.set_turbo(True)


if __name__ == "__main__":
    unittest.main()
