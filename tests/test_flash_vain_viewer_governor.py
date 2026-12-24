#!/usr/bin/env python3
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash_vain_viewer.py"
SPEC = importlib.util.spec_from_file_location("flash_vain_viewer", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class GovernorRuleFileTests(unittest.TestCase):
    def test_validates_exact_executable_names_and_profiles(self):
        rules = MODULE.validate_process_rules({
            "version": 1,
            "rules": [
                {"match": "firefox", "profile": "responsive"},
                {"match": "blender", "profile": "throughput"},
            ],
        })
        self.assertEqual(len(rules), 2)

    def test_rejects_paths_duplicates_and_unknown_profiles(self):
        invalid_values = (
            {"version": 1, "rules": [{"match": "/usr/bin/firefox", "profile": "responsive"}]},
            {"version": 1, "rules": [
                {"match": "firefox", "profile": "responsive"},
                {"match": "firefox", "profile": "background"},
            ]},
            {"version": 1, "rules": [{"match": "firefox", "profile": "realtime"}]},
        )
        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                MODULE.validate_process_rules(value)

    def test_save_and_load_use_private_user_owned_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config" / "flash-performance-tuner" / "process-rules.json"
            with patch.object(MODULE, "process_rules_path", return_value=path):
                ok, message = MODULE.save_process_rules([
                    {"match": "firefox", "profile": "responsive"},
                ])
                rules, error = MODULE.load_process_rules()
            self.assertTrue(ok, message)
            self.assertEqual(rules, [{"match": "firefox", "profile": "responsive"}])
            self.assertEqual(error, "")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_refuses_to_follow_a_symlinked_rules_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "elsewhere.json"
            target.write_text('{"version":1,"rules":[]}', encoding="utf-8")
            rules_dir = root / "config" / "flash-performance-tuner"
            rules_dir.mkdir(parents=True)
            rules_file = rules_dir / "process-rules.json"
            rules_file.symlink_to(target)
            with patch.object(MODULE, "process_rules_path", return_value=rules_file):
                ok, _ = MODULE.save_process_rules([])
                rules, error = MODULE.load_process_rules()
            self.assertFalse(ok)
            self.assertEqual(rules, [])
            self.assertIn("symbolic link", error)


class ProcFixture:
    @staticmethod
    def write_stat(path: Path, pid: int, name: str, start: int):
        fields = ["0"] * 37
        fields[0] = "S"
        fields[15] = "20"
        fields[16] = "0"
        fields[17] = "1"
        fields[19] = str(start)
        fields[36] = "1"
        path.write_text(f"{pid} ({name}) " + " ".join(fields) + "\n", encoding="utf-8")

    @classmethod
    def create_process(
        cls, root: Path, pid: int, name: str, uid: int,
        tids: list[int], start: int,
    ) -> None:
        process = root / str(pid)
        task_root = process / "task"
        task_root.mkdir(parents=True)
        (process / "comm").write_text(name + "\n", encoding="utf-8")
        (process / "status").write_text(
            f"Name:\t{name}\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n"
            "Cpus_allowed_list:\t0-3\n",
            encoding="utf-8",
        )
        (process / "exe").symlink_to(f"/usr/bin/{name}")
        cls.write_stat(process / "stat", pid, name, start)
        (process / "io").write_text(
            "read_bytes: 4096\nwrite_bytes: 8192\n",
            encoding="utf-8",
        )
        (process / "oom_score").write_text("20\n", encoding="utf-8")
        (process / "oom_score_adj").write_text("0\n", encoding="utf-8")
        for index, tid in enumerate(tids):
            thread = task_root / str(tid)
            thread.mkdir()
            (thread / "status").write_text(
                f"Name:\t{name}\nCpus_allowed_list:\t0-3\n",
                encoding="utf-8",
            )
            cls.write_stat(thread / "stat", tid, name, start + index + 10)


class GovernorSnapshotTests(unittest.TestCase):
    def test_collects_only_current_users_processes_and_thread_affinity(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc_root = Path(temporary) / "proc"
            proc_root.mkdir()
            current_uid = os.getuid()
            ProcFixture.create_process(proc_root, 101, "firefox", current_uid, [101, 102], 1000)
            ProcFixture.create_process(proc_root, 201, "other", current_uid + 1, [201], 2000)
            rules_file = Path(temporary) / "rules.json"
            rules_file.write_text(json.dumps({
                "version": 1,
                "rules": [{"match": "firefox", "profile": "responsive"}],
            }), encoding="utf-8")
            os.chmod(rules_file, 0o600)
            with (
                patch.object(MODULE, "process_rules_path", return_value=rules_file),
                patch.object(os, "getuid", return_value=current_uid),
            ):
                snapshot = MODULE.collect_process_governor_snapshot(proc_root)
        self.assertEqual([item["pid"] for item in snapshot["processes"]], [101])
        process = snapshot["processes"][0]
        self.assertEqual(process["name"], "firefox")
        self.assertEqual(process["rule_profile"], "responsive")
        self.assertEqual(process["affinity"], "0-3")
        self.assertEqual(process["read_bytes"], "4096")
        self.assertEqual({item["tid"] for item in process["thread_details"]}, {101, 102})

    def test_governor_report_shows_live_threads_and_saved_profiles(self):
        snapshot = {
            "processes": {
                "rules_file": "/home/user/.config/flash-performance-tuner/process-rules.json",
                "rules": [{"match": "firefox", "profile": "responsive"}],
                "rules_error": "",
                "processes": [{
                    "pid": 101, "name": "firefox", "state": "S", "threads": 2,
                    "processor": 1, "affinity": "0-3", "priority": 20, "nice": 0,
                    "read_bytes": "4096", "write_bytes": "8192",
                    "oom_score": "20", "oom_score_adj": "0",
                    "rule_profile": "responsive",
                    "thread_details": [{
                        "tid": 102, "state": "S", "processor": 2,
                        "priority": 20, "nice": 0, "affinity": "0-3",
                    }],
                }],
            },
        }
        report = MODULE.render_report(snapshot, "Governor")
        self.assertIn("firefox", report)
        self.assertIn("TID 102", report)
        self.assertIn("responsive", report)
        self.assertIn("live process list is read-only", report)


if __name__ == "__main__":
    unittest.main()
