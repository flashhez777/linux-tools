#!/usr/bin/env python3
"""Public/private download-path regression tests for Windows 10 appearance installers."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "flash-windows10-light-oled-legacy.sh"
XFCE_INSTALLER = ROOT / "install-flash-windows10-xfce-legacy.sh"


class Windows10AppearanceDownloadTests(unittest.TestCase):
    def run_download_helper(self, helper_source, declarations, call, expected_url):
        with tempfile.TemporaryDirectory(prefix="flash-win10-download-") as temp:
            root = Path(temp)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            output = root / "downloaded-source"
            log = root / "requested-url"
            fake_curl = fake_bin / "curl"
            fake_curl.write_text(
                """#!/bin/sh
set -eu
url=""
output=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    -o) output="$2"; shift 2 ;;
    https://*) url="$1"; shift ;;
    *) shift ;;
  esac
done
[ "$url" = "$EXPECTED_URL" ] || {
  printf 'unexpected URL: %s\\n' "$url" >&2
  exit 22
}
printf '%s\\n' "$url" > "$DOWNLOAD_LOG"
printf 'FLASH_TEST_PUBLIC_ASSET\\n' > "$output"
""",
                encoding="utf-8",
            )
            fake_curl.chmod(0o755)
            harness = (
                "set -Eeuo pipefail\n"
                "warn() { printf '[TEST][WARN] %s\\n' \"$*\" >&2; }\n"
                + declarations
                + "\n"
                + helper_source
                + "\n"
                + call
                + "\n"
            )
            env = os.environ.copy()
            env.pop("GH_TOKEN", None)
            env.pop("GITHUB_TOKEN", None)
            env["PATH"] = str(fake_bin)
            env["EXPECTED_URL"] = expected_url
            env["DOWNLOAD_LOG"] = str(log)
            env["OUTPUT_FILE"] = str(output)
            result = subprocess.run(
                ["/bin/bash", "-c", harness],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "FLASH_TEST_PUBLIC_ASSET\n")
            self.assertEqual(log.read_text(encoding="utf-8").strip(), expected_url)

    def test_theme_engine_downloads_public_repo_asset_without_github_token(self):
        source = CORE.read_text(encoding="utf-8")
        start = source.index("github_auth_token() {")
        end = source.index("\ninfo() {", start)
        helpers = source[start:end]
        expected_url = (
            "https://raw.githubusercontent.com/flashhez777/linux-tools/"
            "commit-123/assets/example.py"
        )
        self.run_download_helper(
            helpers,
            "",
            'download_flash_repo_file "assets/example.py" "commit-123" "$OUTPUT_FILE"',
            expected_url,
        )

    def test_xfce_bootstrap_downloads_public_profile_without_github_token(self):
        source = XFCE_INSTALLER.read_text(encoding="utf-8")
        start = source.index("download_private_profile() {")
        end = source.index("\ncleanup() {", start)
        helper = source[start:end]
        expected_url = (
            "https://raw.githubusercontent.com/flashhez777/linux-tools/"
            "main/flash-windows10-light-oled-legacy.sh"
        )
        declarations = (
            'readonly API_PROFILE_URL="https://api.github.com/repos/flashhez777/linux-tools/contents/flash-windows10-light-oled-legacy.sh?ref=main"\n'
            f'readonly RAW_PROFILE_URL="{expected_url}"\n'
            'github_auth_token() { printf ""; }\n'
        )
        self.run_download_helper(
            helper,
            declarations,
            'download_private_profile "$OUTPUT_FILE"',
            expected_url,
        )


if __name__ == "__main__":
    unittest.main()
