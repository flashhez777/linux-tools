#!/usr/bin/env python3
"""Regression tests for the FLASH Termux Node.js installer."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install-nodejs-termux.sh"


class NodejsTermuxInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_documents_termux_install_and_skip_update(self):
        result = subprocess.run(["bash", str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in ("nodejs-lts", "npm", "--skip-update", "Termux"):
            self.assertIn(value, result.stdout)

    def test_uses_termux_packages_and_verifies_both_commands(self):
        for value in ("pkg update -y", "pkg install -y nodejs-lts",
                      "pkg install -y nodejs", "pkg install -y npm",
                      "node --version", "npm --version", "process.versions.node"):
            self.assertIn(value, self.source)

    def test_does_not_use_root_or_upgrade_unrelated_packages(self):
        for value in ("sudo", "apt upgrade", "pkg upgrade", "chmod 777"):
            self.assertNotIn(value, self.source)

    def test_installs_lts_then_npm_only_when_missing(self):
        with tempfile.TemporaryDirectory(prefix="flash-nodejs-test-") as temp:
            root = Path(temp)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            prefix = root / "data/data/com.termux/files/usr"
            prefix.mkdir(parents=True)
            log = root / "pkg.log"
            pkg = fake_bin / "pkg"
            pkg.write_text("""#!/bin/sh
set -eu
printf '%s\\n' "$*" >> "$PKG_LOG"
if [ "$1" = install ]; then
  case " $* " in
    *' nodejs-lts '*)
      cat > "$FAKE_BIN/node" <<'NODE'
#!/bin/sh
case "${1:-}" in
  --version) echo v24.24.0 ;;
  -e) exit 0 ;;
  *) exit 2 ;;
esac
NODE
      chmod +x "$FAKE_BIN/node"
      ;;
    *' npm '*)
      cat > "$FAKE_BIN/npm" <<'NPM'
#!/bin/sh
echo 11.6.0
NPM
      chmod +x "$FAKE_BIN/npm"
      ;;
  esac
fi
""", encoding="utf-8")
            pkg.chmod(0o755)
            env = os.environ.copy()
            env.update({"PATH": str(fake_bin) + os.pathsep + "/usr/bin:/bin", "PREFIX": str(prefix),
                        "PKG_LOG": str(log), "FAKE_BIN": str(fake_bin)})
            result = subprocess.run(["bash", str(SCRIPT)], env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text(encoding="utf-8").splitlines()
            self.assertIn("update -y", calls)
            self.assertIn("install -y nodejs-lts", calls)
            self.assertIn("install -y npm", calls)
            self.assertIn("Node.js runtime test: SUCCESS", result.stdout)
            self.assertIn("Node.js: v24.24.0", result.stdout)
            self.assertIn("npm: 11.6.0", result.stdout)


if __name__ == "__main__":
    unittest.main()
