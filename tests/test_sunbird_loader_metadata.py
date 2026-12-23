#!/usr/bin/env python3
"""Regression tests for Sunbird's published loader metadata formats.

Run with: python3 -m unittest discover -s tests -v
"""
import unittest


def resolve_loader_metadata(manifest, discord_build, platform):
    """Resolve the correct loader asset, version and CRC from version.json."""
    filename = f"libphoenix-{platform}.so"
    mapped = manifest.get("discord_loaders", {}).get(discord_build)
    mapped_crc = mapped.get("crcs", {}).get(platform) if mapped is not None else None
    if mapped_crc is not None:
        version = mapped.get("version")
        release = mapped.get("release")
        if not release or not version:
            raise ValueError(f"Incomplete mapped loader metadata for {discord_build}")
        return f"loaders/{release}/{filename}", version, int(mapped_crc)

    version = manifest.get("loader")
    crc = manifest.get("loader_crcs", {}).get(filename)
    if not version or crc is None:
        raise ValueError(f"No published loader metadata for {platform}")
    return f"plugins/{filename}", version, int(crc)


class LoaderMetadataTests(unittest.TestCase):
    def test_current_build_reads_nested_loader_crcs(self):
        manifest = {
            "loader": "2026.12.21.2130-8e0c24c29",
            "loader_crcs": {"libphoenix-linux-x86_64.so": 4003775645},
            "discord_loaders": {},
        }
        self.assertEqual(
            resolve_loader_metadata(manifest, "2.0.101652", "linux-x86_64"),
            (
                "plugins/libphoenix-linux-x86_64.so",
                "2026.12.21.2130-8e0c24c29",
                4003775645,
            ),
        )

    def test_older_supported_build_uses_its_mapped_loader(self):
        manifest = {
            "loader": "2026.12.21.2130-8e0c24c29",
            "loader_crcs": {"libphoenix-linux-x86_64.so": 4003775645},
            "discord_loaders": {
                "2.0.100825": {
                    "release": "v0.8.5",
                    "version": "2026.12.17.1810-f215d3acb",
                    "crcs": {"linux-x86_64": 3724143258},
                }
            },
        }
        self.assertEqual(
            resolve_loader_metadata(manifest, "2.0.100825", "linux-x86_64"),
            (
                "loaders/v0.8.5/libphoenix-linux-x86_64.so",
                "2026.12.17.1810-f215d3acb",
                3724143258,
            ),
        )

    def test_missing_loader_crc_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "No published loader metadata"):
            resolve_loader_metadata(
                {"loader": "2026.12.21.2130", "loader_crcs": {}},
                "2.0.101652",
                "linux-x86_64",
            )

    def test_platform_without_historical_crc_uses_current_loader(self):
        manifest = {
            "loader": "2026.12.21.2130",
            "loader_crcs": {"libphoenix-linux-aarch64.so": 3945845877},
            "discord_loaders": {
                "0.1.0.2498": {
                    "release": "v0.8.2",
                    "version": "2026.12.12.2131",
                    "crcs": {"linux-x86_64": 427774730},
                }
            },
        }
        self.assertEqual(
            resolve_loader_metadata(manifest, "0.1.0.2498", "linux-aarch64"),
            ("plugins/libphoenix-linux-aarch64.so", "2026.12.21.2130", 3945845877),
        )

    def test_incomplete_historical_mapping_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete mapped loader metadata"):
            resolve_loader_metadata(
                {
                    "loader": "2026.12.21.2130",
                    "loader_crcs": {"libphoenix-linux-x86_64.so": 4003775645},
                    "discord_loaders": {
                        "2.0.100825": {
                            "release": None,
                            "version": None,
                            "crcs": {"linux-x86_64": 3724143258},
                        }
                    },
                },
                "2.0.100825",
                "linux-x86_64",
            )


if __name__ == "__main__":
    unittest.main()
