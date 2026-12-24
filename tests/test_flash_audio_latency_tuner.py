#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-audio-latency-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_audio_latency_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class PipeWireParsingTests(unittest.TestCase):
    def test_reads_pipewire_settings_metadata_format(self):
        output = """Found "settings" metadata 3
update: id:0 key:'clock.quantum' value:'1024' type:'Spa:Pod:Int'
update: id:0 key:'clock.min-quantum' value:'128' type:'Spa:Pod:Int'
update: id:0 key:'clock.max-quantum' value:'2048' type:'Spa:Pod:Int'
update: id:0 key:'clock.force-quantum' value:'0' type:'Spa:Pod:Int'
"""
        self.assertEqual(MODULE.read_pipewire_settings(output), {
            "clock.quantum": 1024,
            "clock.min-quantum": 128,
            "clock.max-quantum": 2048,
            "clock.force-quantum": 0,
        })

    def test_ignores_missing_and_non_numeric_metadata_values(self):
        output = """update: id:0 key:'clock.quantum' value:'auto' type:'Spa:Pod:Int'
update: id:0 key:'clock.min-quantum' value:''
update: id:0 key:'clock.rate' value:'48000' type:'Spa:Pod:Int'
"""
        self.assertEqual(MODULE.read_pipewire_settings(output), {
            "clock.rate": 48000,
        })

    def test_reads_key_value_table_format(self):
        output = """clock.quantum: 512
clock.rate: 48000
clock.force-quantum: 0
"""
        self.assertEqual(MODULE.read_pipewire_settings(output), {
            "clock.quantum": 512,
            "clock.rate": 48000,
            "clock.force-quantum": 0,
        })

    def test_pw_top_error_parser_reads_err_column(self):
        output = """S ID  QUANT   RATE  WAIT  BUSY  W/Q  B/Q ERR  NAME
R 62  256     48000 0.1   0.3   1.0  2.0  0    alsa_output
R 63  256     48000 0.2   0.4   1.1  2.1  3    alsa_input
"""
        self.assertEqual(MODULE.parse_pw_top_errors(output), 3)

    def test_pw_top_error_parser_sums_errors_across_pipewire_nodes(self):
        output = """S ID  QUANT   RATE  WAIT  BUSY  W/Q  B/Q ERR  NAME
R 62  256     48000 0.1   0.3   1.0  2.0  2    alsa_output
R 63  256     48000 0.2   0.4   1.1  2.1  3    alsa_input
"""
        self.assertEqual(MODULE.parse_pw_top_errors(output), 5)

    def test_pw_top_parser_returns_none_when_no_err_column_exists(self):
        self.assertIsNone(MODULE.parse_pw_top_errors("No PipeWire graph data"))


class QuantumPolicyTests(unittest.TestCase):
    def test_quantum_increases_immediately_after_xruns(self):
        self.assertEqual(MODULE.choose_next_quantum(128, True, 0), 256)
        self.assertEqual(MODULE.choose_next_quantum(256, True, 0), 512)
        self.assertEqual(MODULE.choose_next_quantum(1024, True, 0), 2048)

    def test_quantum_only_decreases_after_six_stable_cycles(self):
        self.assertEqual(MODULE.choose_next_quantum(512, False, 5), 512)
        self.assertEqual(MODULE.choose_next_quantum(512, False, 6), 256)
        self.assertEqual(MODULE.choose_next_quantum(256, False, 6), 128)

    def test_quantum_respects_pipewire_min_and_max(self):
        settings = {"clock.quantum": 1024, "clock.min-quantum": 256, "clock.max-quantum": 512}
        self.assertEqual(MODULE.clamp_quantum(128, settings), 256)
        self.assertEqual(MODULE.clamp_quantum(1024, settings), 512)


    def test_powersave_latency_floor_prevents_adaptive_reduction_below_1024(self):
        settings = {"clock.quantum": 1024, "clock.min-quantum": 1024, "clock.max-quantum": 2048}
        self.assertEqual(MODULE.clamp_quantum(256, settings), 1024)
        self.assertEqual(MODULE.choose_next_quantum(1024, True, 0, 1024, 2048), 2048)
        self.assertEqual(MODULE.choose_next_quantum(2048, False, 6, 1024, 2048), 1024)

class AudioLifecycleTests(unittest.TestCase):
    def with_state(self, temporary):
        state_dir = Path(temporary) / "state"
        state_file = state_dir / "original-settings.json"
        return state_dir, state_file

    def test_pipewire_unavailable_does_not_change_anything(self):
        with patch.object(MODULE, "read_settings", return_value=None), \
             patch.object(MODULE, "write_quantum") as write:
            result = MODULE.apply_cycle()
        self.assertFalse(result["active"])
        write.assert_not_called()

    def test_force_quantum_owned_by_an_application_is_not_overridden(self):
        settings = {"clock.quantum": 1024, "clock.force-quantum": 256}
        with patch.object(MODULE, "read_settings", return_value=settings), \
             patch.object(MODULE, "write_quantum") as write:
            result = MODULE.apply_cycle()
        self.assertFalse(result["active"])
        write.assert_not_called()

    def test_startup_saves_original_before_applying_moderate_256_frame_quantum(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            settings = {"clock.quantum": 1024, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=0), \
                 patch.object(MODULE, "write_quantum", return_value=True) as write:
                result = MODULE.apply_cycle()
                state = MODULE.load_state()
            self.assertTrue(result["active"])
            self.assertEqual(result["quantum"], 256)
            self.assertEqual(state["original_quantum"], 1024)
            self.assertEqual(state["applied_quantum"], 256)
            write.assert_called_once_with(256)

    def test_xrun_observation_increases_quantum(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            state_dir.mkdir()
            state_file.write_text(
                '{"original_quantum": 1024, "applied_quantum": 256, "stable_cycles": 0, "last_xruns": 1}',
                encoding="utf-8",
            )
            settings = {"clock.quantum": 256, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=2), \
                 patch.object(MODULE, "write_quantum", return_value=True) as write:
                result = MODULE.apply_cycle()
            self.assertEqual(result["quantum"], 512)
            write.assert_called_once_with(512)

    def test_existing_xrun_total_is_not_treated_as_a_new_xrun(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            state_dir.mkdir()
            state_file.write_text(
                '{"original_quantum": 1024, "applied_quantum": 512, "stable_cycles": 2, "last_xruns": 7}',
                encoding="utf-8",
            )
            settings = {"clock.quantum": 512, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=7), \
                 patch.object(MODULE, "write_quantum") as write:
                result = MODULE.apply_cycle()
            self.assertEqual(result["quantum"], 512)
            write.assert_not_called()

    def test_no_xrun_telemetry_does_not_lower_latency_blindly(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            settings = {"clock.quantum": 1024, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=None), \
                 patch.object(MODULE, "write_quantum") as write:
                result = MODULE.apply_cycle()
            self.assertEqual(result["quantum"], 1024)
            write.assert_not_called()

    def test_initial_xruns_keep_the_current_higher_latency_quantum(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            settings = {"clock.quantum": 1024, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=2), \
                 patch.object(MODULE, "write_quantum") as write:
                result = MODULE.apply_cycle()
            self.assertEqual(result["quantum"], 1024)
            write.assert_not_called()

    def test_stable_pipewire_samples_lower_initial_baseline_after_six_cycles(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            state_dir.mkdir()
            state_file.write_text(
                '{"original_quantum": 1024, "applied_quantum": null, "stable_cycles": 5, "last_xruns": 0}',
                encoding="utf-8",
            )
            settings = {"clock.quantum": 1024, "clock.min-quantum": 128, "clock.max-quantum": 1024}
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value=settings), \
                 patch.object(MODULE, "read_xrun_count", return_value=0), \
                 patch.object(MODULE, "write_quantum", return_value=True) as write:
                result = MODULE.apply_cycle()
            self.assertEqual(result["quantum"], 512)
            write.assert_called_once_with(512)

    def test_audio_restore_only_reverts_the_value_flash_applied(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            state_dir.mkdir()
            state_file.write_text(
                '{"original_quantum": 1024, "applied_quantum": 256}',
                encoding="utf-8",
            )
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value={"clock.quantum": 256}), \
                 patch.object(MODULE, "write_quantum", return_value=True) as write:
                message = MODULE.restore_audio_settings()
            self.assertIn("Restored original", message)
            write.assert_called_once_with(1024)
            self.assertFalse(state_file.exists())

    def test_audio_restore_yields_to_external_quantum_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_dir, state_file = self.with_state(temporary)
            state_dir.mkdir()
            state_file.write_text(
                '{"original_quantum": 1024, "applied_quantum": 256}',
                encoding="utf-8",
            )
            with patch.object(MODULE, "STATE_DIR", state_dir), \
                 patch.object(MODULE, "STATE_FILE", state_file), \
                 patch.object(MODULE, "read_settings", return_value={"clock.quantum": 512}), \
                 patch.object(MODULE, "write_quantum") as write:
                message = MODULE.restore_audio_settings()
            self.assertIn("another component changed it", message)
            write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
