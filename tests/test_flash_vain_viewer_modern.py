#!/usr/bin/env python3
"""Tests for the FLASH VAIN modern hardware explorer."""
import unittest
from unittest import mock
import flash_vain_viewer_modern as modern

class ModernExplorerTests(unittest.TestCase):
    def test_clear_tree_items_is_safe_when_tree_starts_empty(self):
        class FakeTree:
            def __init__(self, items):
                self.items = list(items)
                self.deleted = []
            def get_children(self):
                return tuple(self.items)
            def delete(self, *items):
                if not items:
                    raise TypeError("delete requires at least one tree item")
                self.deleted.extend(items)
                self.items = [item for item in self.items if item not in items]

        empty = FakeTree([])
        modern.clear_tree_items(empty)
        self.assertEqual(empty.deleted, [])
        self.assertEqual(empty.items, [])

        populated = FakeTree(["sensor-1", "sensor-2"])
        modern.clear_tree_items(populated)
        self.assertEqual(populated.deleted, ["sensor-1", "sensor-2"])
        self.assertEqual(populated.items, [])

    def test_cpu_page_selects_cpu_related_fields_without_network_noise(self):
        snapshot={"cpu":{"identity":{"model_name":"Example CPU"}},
                  "hardware":{"cpu_topology":[{"cpu":0,"core":0}]},
                  "network":{"interfaces":[{"name":"eth0"}]}}
        rows=modern.flatten_snapshot_rows(snapshot,"CPU")
        self.assertIn("Example CPU",str(rows))
        self.assertIn("cpu_topology",str(rows))
        self.assertNotIn("eth0",str(rows))

    def test_all_details_search_is_case_insensitive(self):
        snapshot={"hardware":{"usb_devices":[{"device":"1-1","product":"Game Controller"}]},
                  "memory":{"generation":"DDR5"}}
        rows=modern.flatten_snapshot_rows(snapshot,"All Details","controller")
        self.assertTrue(rows)
        self.assertTrue(any("Game Controller" in row[1] for row in rows))
        self.assertFalse(any("DDR5" in row[1] for row in rows))

    def test_empty_sections_are_explicit(self):
        rows=modern.flatten_snapshot_rows({"advanced":{"gpus":[]}},"All Details")
        self.assertTrue(any("No entries exposed" in row[1] for row in rows))

    def test_tree_data_is_bounded(self):
        snapshot={"devices":[{"device":f"dev-{i}","index":i} for i in range(5000)]}
        rows=modern.flatten_snapshot_rows(snapshot,"All Details",max_rows=125)
        self.assertEqual(len(rows),125)

    def test_live_collector_uses_read_only_families(self):
        with (mock.patch.object(modern,"collect_hwmon_tree",return_value=[{"chip":"coretemp"}]),
              mock.patch.object(modern,"collect_thermal",return_value={"zones":[]}),
              mock.patch.object(modern,"collect_power_supplies",return_value=[]),
              mock.patch.object(modern.core,"collect_cpufreq",return_value=[])):
            result=modern.collect_live_telemetry()
        self.assertTrue(result["live"]["read_only"])
        self.assertEqual(result["live"]["hwmon"],[{"chip":"coretemp"}])
        self.assertIn("sampled_at",result["live"])

    def test_frontend_keeps_existing_probe_and_safe_control_actions(self):
        source=open(modern.__file__,encoding="utf-8").read()
        for action in ("deep_probe","read_spd","load_msr","set_cpu_policy",
                       "set_pci_runtime_power","export_report"):
            self.assertIn(action,source)
        self.assertIn("Treeview",source)
        self.assertIn("DETAIL INSPECTOR",source)
        self.assertIn("NO RAW REGISTER WRITES",source)

if __name__=="__main__":
    unittest.main()
