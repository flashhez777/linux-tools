#!/usr/bin/env python3
"""Tests for safe per-user restoration of saved X11 CTM hue/saturation profiles."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "flash_intel_ctm_restore.py"
spec = importlib.util.spec_from_file_location("flash_intel_ctm_restore", MODULE)
restore = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(restore)


class FakeRunner:
    def __init__(self, matrix=None, *, available=True, shared=False):
        self.matrix = list(matrix or (1, 0, 0, 0, 1, 0, 0, 0, 1))
        self.available = available
        self.shared = shared
        self.set_calls = []

    def __call__(self, args, **kwargs):
        from subprocess import CompletedProcess
        if args[1] == "probe":
            payload = {
                "available": self.available,
                "shared_crtc": self.shared,
                "matrix": self.matrix,
                "reason": "not available",
            }
            return CompletedProcess(args, 0, json.dumps(payload), "")
        if args[1] == "set":
            self.set_calls.append(args)
            self.matrix = [float(value) for value in args[3:12]]
            return CompletedProcess(args, 0, '{"applied":true}', "")
        return CompletedProcess(args, 2, "", "unsupported command")


def saved_state(base, last, *, hue=32, saturation=135, temperature=6500):
    return {
        "version": 1,
        "outputs": {
            "eDP-1": {
                "base_matrix": list(base),
                "last_applied_matrix": list(last),
                "hue": hue,
                "saturation": saturation,
                "temperature": temperature,
            }
        },
    }


class CTMRestoreTests(unittest.TestCase):
    def test_module_exists_and_imports(self):
        self.assertTrue(MODULE.is_file())
        self.assertIsNotNone(restore)

    def test_restores_saved_hue_and_saturation_when_current_ctm_is_the_saved_base(self):
        base = [1, 0, 0, 0, 1, 0, 0, 0, 1]
        runner = FakeRunner(matrix=base)
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "ctm-state.json"
            saved_last = restore.compose_saved_adjustment(base, 32, 135, 6500)
            state_file.write_text(json.dumps(saved_state(base, saved_last)), encoding="utf-8")
            result = restore.restore_saved_ctm_states(state_file, "/fake/ctm-helper", runner=runner)
            updated = json.loads(state_file.read_text(encoding="utf-8"))
        self.assertEqual(result[0]["status"], "restored")
        self.assertEqual(len(runner.set_calls), 1)
        self.assertNotEqual(runner.matrix, base)
        self.assertTrue(restore.matrices_close(updated["outputs"]["eDP-1"]["last_applied_matrix"], runner.matrix))

    def test_does_not_reapply_when_saved_transform_is_already_active(self):
        base = [1, 0, 0, 0, 1, 0, 0, 0, 1]
        pipeline = restore.color_pipeline
        applied = restore.compose_saved_adjustment(base, 32, 135, 6500)
        runner = FakeRunner(matrix=applied)
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "ctm-state.json"
            state_file.write_text(json.dumps(saved_state(base, applied)), encoding="utf-8")
            result = restore.restore_saved_ctm_states(state_file, "/fake/ctm-helper", runner=runner)
        self.assertEqual(result[0]["status"], "already-applied")
        self.assertEqual(runner.set_calls, [])

    def test_preserves_an_external_ctm_instead_of_overwriting_it(self):
        base = [1, 0, 0, 0, 1, 0, 0, 0, 1]
        external = [0.9, 0, 0, 0, 1.1, 0, 0, 0, 1]
        runner = FakeRunner(matrix=external)
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "ctm-state.json"
            state_file.write_text(json.dumps(saved_state(base, base)), encoding="utf-8")
            result = restore.restore_saved_ctm_states(state_file, "/fake/ctm-helper", runner=runner)
        self.assertEqual(result[0]["status"], "external-change")
        self.assertEqual(runner.set_calls, [])

    def test_skips_wayland_unavailable_and_shared_crtc_outputs(self):
        base = [1, 0, 0, 0, 1, 0, 0, 0, 1]
        for runner in (FakeRunner(matrix=base, available=False), FakeRunner(matrix=base, shared=True)):
            with self.subTest(runner=runner):
                with tempfile.TemporaryDirectory() as tmp:
                    state_file = Path(tmp) / "ctm-state.json"
                    state_file.write_text(json.dumps(saved_state(base, base)), encoding="utf-8")
                    result = restore.restore_saved_ctm_states(state_file, "/fake/ctm-helper", runner=runner)
                self.assertEqual(result[0]["status"], "unavailable")
                self.assertEqual(runner.set_calls, [])

    def test_rejects_malformed_or_out_of_range_saved_state_without_writing(self):
        invalid = saved_state([1] * 8, [1] * 9)
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "ctm-state.json"
            state_file.write_text(json.dumps(invalid), encoding="utf-8")
            runner = FakeRunner()
            result = restore.restore_saved_ctm_states(state_file, "/fake/ctm-helper", runner=runner)
        self.assertEqual(result[0]["status"], "invalid-state")
        self.assertEqual(runner.set_calls, [])

    def test_rejects_symlinked_ctm_state_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real.json"
            link = root / "ctm-state.json"
            real.write_text(json.dumps({"version": 1, "outputs": {}}), encoding="utf-8")
            link.symlink_to(real)
            result = restore.restore_saved_ctm_states(link, "/fake/ctm-helper", runner=FakeRunner())
        self.assertEqual(result[0]["status"], "unsafe-state-file")


if __name__ == "__main__":
    unittest.main()
