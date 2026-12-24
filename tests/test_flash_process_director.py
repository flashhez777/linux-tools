#!/usr/bin/env python3
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-process-director.py"
SPEC = importlib.util.spec_from_file_location("flash_process_director", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class ProcessDirectorPathTests(unittest.TestCase):
    def test_cpu_engine_path_is_resolved_from_real_script_not_cli_symlink(self):
        self.assertEqual(MODULE.TUNER_PATH, MODULE_PATH.resolve().with_name("flash-performance-tuner.py"))
        self.assertTrue(MODULE.TUNER_PATH.is_file())


class ProcessRuleValidationTests(unittest.TestCase):
    def test_accepts_exact_name_and_known_profile(self):
        rules = MODULE.validate_rules({
            "version": 1,
            "rules": [{"match": "firefox", "profile": "responsive"}],
        })
        self.assertEqual(rules, [{"match": "firefox", "profile": "responsive"}])

    def test_rejects_path_based_and_duplicate_matches(self):
        with self.assertRaises(ValueError):
            MODULE.validate_rules({
                "version": 1,
                "rules": [{"match": "/usr/bin/firefox", "profile": "responsive"}],
            })
        with self.assertRaises(ValueError):
            MODULE.validate_rules({
                "version": 1,
                "rules": [
                    {"match": "firefox", "profile": "responsive"},
                    {"match": "firefox", "profile": "background"},
                ],
            })

    def test_rejects_unknown_scheduler_profile(self):
        with self.assertRaises(ValueError):
            MODULE.validate_rules({
                "version": 1,
                "rules": [{"match": "firefox", "profile": "realtime"}],
            })

    def test_empty_config_is_created_without_adding_automatic_rules(self):
        with tempfile.TemporaryDirectory() as temporary:
            config_dir = Path(temporary) / "config"
            config_file = config_dir / "process-rules.json"
            with patch.object(MODULE, "CONFIG_DIR", config_dir), \
                 patch.object(MODULE, "CONFIG_FILE", config_file):
                self.assertTrue(MODULE.init_config())
                config = json.loads(config_file.read_text(encoding="utf-8"))
                self.assertEqual(config["rules"], [])
                self.assertFalse(MODULE.init_config())
                self.assertEqual(MODULE.load_rules(), [])

    def test_mmcss_enable_seeds_exact_process_rules_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            config_dir = Path(temporary) / "config"
            config_file = config_dir / "process-rules.json"
            with patch.object(MODULE, "CONFIG_DIR", config_dir), \
                 patch.object(MODULE, "CONFIG_FILE", config_file):
                MODULE.init_config()
                result = MODULE.seed_default_rules()
                rules = MODULE.load_rules()
                matches = {item["match"] for item in rules}
                self.assertTrue(result["seeded"])
                self.assertIn("pipewire", matches)
                self.assertIn("steam", matches)
                self.assertIn("gamescope", matches)
                self.assertIn("dwm", matches)
                self.assertIn("gnome-shell", matches)
                self.assertIn("updatedb", matches)
                self.assertEqual(len(matches), len(rules))
                self.assertFalse(MODULE.seed_default_rules()["seeded"])

    def test_mmcss_enable_preserves_custom_rules_and_explicit_disable(self):
        with tempfile.TemporaryDirectory() as temporary:
            config_dir = Path(temporary) / "config"
            config_file = config_dir / "process-rules.json"
            config_dir.mkdir()
            config_file.write_text(json.dumps({
                "version": 1,
                "rules": [{"match": "my-game", "profile": "performance"}],
            }), encoding="utf-8")
            with patch.object(MODULE, "CONFIG_DIR", config_dir), \
                 patch.object(MODULE, "CONFIG_FILE", config_file):
                result = MODULE.seed_default_rules()
                self.assertFalse(result["seeded"])
                self.assertEqual(MODULE.load_rules(), [
                    {"match": "my-game", "profile": "performance"}
                ])

                config = json.loads(config_file.read_text(encoding="utf-8"))
                config["rules"] = []
                config["defaults_seeded"] = True
                config_file.write_text(json.dumps(config), encoding="utf-8")
                result = MODULE.seed_default_rules()
                self.assertFalse(result["seeded"])
                self.assertEqual(MODULE.load_rules(), [])


class ProcessFixture:
    @staticmethod
    def write_stat(path: Path, pid: int, name: str, start: int):
        tail = ["S"] + ["0"] * 18 + [str(start)]
        path.write_text(
            f"{pid} ({name}) " + " ".join(tail) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def make_process(
        cls, root: Path, pid: int, name: str, uid: int,
        tids: list[int], start: int,
    ) -> None:
        proc = root / str(pid)
        task_root = proc / "task"
        task_root.mkdir(parents=True)
        (proc / "comm").write_text(name + "\n", encoding="utf-8")
        (proc / "status").write_text(
            f"Name:\t{name}\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n",
            encoding="utf-8",
        )
        (proc / "exe").symlink_to(f"/usr/bin/{name}")
        cls.write_stat(proc / "stat", pid, name, start)
        for index, tid in enumerate(tids):
            thread = task_root / str(tid)
            thread.mkdir()
            cls.write_stat(thread / "stat", tid, name, start + index + 10)


class ProcessDirectorLifecycleTests(unittest.TestCase):
    def test_only_current_users_matching_processes_are_discovered(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            uid = os.getuid()
            ProcessFixture.make_process(root, 100, "firefox", uid, [100, 101], 1000)
            ProcessFixture.make_process(root, 200, "firefox", uid + 1, [200], 2000)
            ProcessFixture.make_process(root, 300, "chrome", uid, [300], 3000)
            rules = [{"match": "firefox", "profile": "responsive"}]
            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE.os, "sched_getaffinity", return_value={0, 1}),
                patch.object(MODULE.os, "getpriority", return_value=0),
            ):
                threads = MODULE.discover_user_threads(rules)
        self.assertEqual({item["tid"] for item in threads}, {100, 101})
        self.assertTrue(all(item["profile"] == "responsive" for item in threads))

    def test_background_rule_applies_only_to_matching_user_threads_and_restores(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            proc_root = base / "proc"
            proc_root.mkdir()
            uid = os.getuid()
            ProcessFixture.make_process(proc_root, 100, "worker", uid, [100, 101], 1000)
            ProcessFixture.make_process(proc_root, 200, "worker", uid + 1, [200], 2000)
            config_dir = base / "config"
            config_file = config_dir / "process-rules.json"
            state_dir = base / "state"
            state_file = state_dir / "state.json"
            config_dir.mkdir()
            config_file.write_text(json.dumps({
                "version": 1,
                "rules": [{"match": "worker", "profile": "background"}],
            }), encoding="utf-8")
            os.chmod(config_file, 0o600)
            affinities = {100: {0, 1, 2, 3}, 101: {0, 1, 2, 3}, 200: {0, 1, 2, 3}}
            nice_values = {100: 0, 101: 0, 200: 0}
            topology = {
                "online_cpus": [0, 1, 2, 3],
                "performance_cpus": [0, 1],
                "efficiency_cpus": [2, 3],
                "low_power_efficiency_cpus": [],
                "primary_cpus": [0, 1],
            }

            def set_affinity(tid, mask):
                affinities[tid] = set(mask)

            def set_nice(_which, tid, value):
                nice_values[tid] = value

            with (
                patch.object(MODULE, "PROC_ROOT", proc_root),
                patch.object(MODULE, "CONFIG_DIR", config_dir),
                patch.object(MODULE, "CONFIG_FILE", config_file),
                patch.object(MODULE, "STATE_DIR", state_dir),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.TUNER, "discover_cpu_topology", return_value=topology),
                patch.object(MODULE.TUNER, "select_cpu_profile_cpu_set", return_value={2, 3}),
                patch.object(MODULE.os, "sched_getaffinity", side_effect=lambda tid: set(affinities[tid])),
                patch.object(MODULE.os, "sched_setaffinity", side_effect=set_affinity),
                patch.object(MODULE.os, "getpriority", side_effect=lambda _which, tid: nice_values[tid]),
                patch.object(MODULE.os, "setpriority", side_effect=set_nice),
            ):
                result = MODULE.apply_rules_cycle()
                self.assertEqual(affinities[100], {2, 3})
                self.assertEqual(affinities[101], {2, 3})
                self.assertEqual(affinities[200], {0, 1, 2, 3})
                self.assertEqual(nice_values[100], 5)
                self.assertEqual(nice_values[101], 5)
                self.assertEqual(nice_values[200], 0)
                state = MODULE.load_json(state_file)
                restored = MODULE.restore_state(state, proc_root)

            self.assertEqual(result["applied"], 4)
            self.assertEqual(restored["restored_affinity"], 2)
            self.assertEqual(restored["restored_nice"], 2)
            self.assertEqual(affinities[100], {0, 1, 2, 3})
            self.assertEqual(affinities[101], {0, 1, 2, 3})
            self.assertEqual(nice_values[100], 0)
            self.assertEqual(nice_values[101], 0)

    def test_changed_rules_signature_is_saved_even_without_matching_processes(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "state" / "state.json"
            old_state = {"version": MODULE.VERSION, "rules_signature": "old", "threads": []}
            state_file.parent.mkdir(parents=True)
            state_file.write_text(json.dumps(old_state), encoding="utf-8")
            rules = [{"match": "future-app", "profile": "responsive"}]
            with (
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE, "load_rules", return_value=rules),
                patch.object(MODULE, "discover_user_threads", return_value=[]),
                patch.object(MODULE.TUNER, "discover_cpu_topology", return_value={}),
            ):
                first = MODULE.apply_rules_cycle()
                saved = MODULE.load_json(state_file)
                second = MODULE.apply_rules_cycle()
            self.assertEqual(first["matched_threads"], 0)
            self.assertEqual(second["matched_threads"], 0)
            self.assertEqual(saved["rules_signature"], MODULE.config_signature(rules))
            self.assertEqual(saved["threads"], [])

    def test_empty_rules_discard_stale_snapshot_after_rollback(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_file = Path(temporary) / "state.json"
            state_file.write_text(json.dumps({
                "version": MODULE.VERSION,
                "rules_signature": "old-generation",
                "threads": [],
            }), encoding="utf-8")
            with patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "load_rules", return_value=[]):
                result = MODULE.apply_rules_cycle()
            self.assertFalse(state_file.exists())
            self.assertEqual(result["applied"], 0)

    def test_restore_does_not_overwrite_user_changes_after_director_applies(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc_root = Path(temporary) / "proc"
            proc_root.mkdir()
            uid = os.getuid()
            ProcessFixture.make_process(proc_root, 100, "worker", uid, [100], 1000)
            affinities = {100: {0, 1}}
            nice_values = {100: 5}
            state = {
                "threads": [{
                    "pid": 100, "tid": 100, "comm": "worker",
                    "process_start": MODULE.proc_start_time(proc_root / "100" / "stat"),
                    "thread_start": MODULE.proc_start_time(proc_root / "100" / "task" / "100" / "stat"),
                    "original_affinity": [0, 1, 2, 3],
                    "applied_affinity": [0, 1],
                    "original_nice": 0,
                    "applied_nice": 5,
                }]
            }
            affinities[100] = {2, 3}
            nice_values[100] = 2
            with (
                patch.object(MODULE.os, "sched_getaffinity", side_effect=lambda tid: set(affinities[tid])),
                patch.object(MODULE.os, "sched_setaffinity", side_effect=lambda tid, mask: affinities.__setitem__(tid, set(mask))),
                patch.object(MODULE.os, "getpriority", side_effect=lambda _which, tid: nice_values[tid]),
                patch.object(MODULE.os, "setpriority", side_effect=lambda _which, tid, value: nice_values.__setitem__(tid, value)),
            ):
                result = MODULE.restore_state(state, proc_root)
            self.assertEqual(result["restored_affinity"], 0)
            self.assertEqual(result["restored_nice"], 0)
            self.assertEqual(affinities[100], {2, 3})
            self.assertEqual(nice_values[100], 2)


if __name__ == "__main__":
    unittest.main()
