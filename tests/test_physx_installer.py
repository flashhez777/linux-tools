#!/usr/bin/env python3
"""Contract tests for the FLASH Kali multi-vendor PhysX installer."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-physx-kali.sh"


class PhysXInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_runs_without_privileges_or_system_changes(self):
        result = subprocess.run(
            ["bash", str(SCRIPT), "--help"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--gpu auto|on|off", result.stdout)
        self.assertIn("--diagnose", result.stdout)
        self.assertIn("--uninstall", result.stdout)
        self.assertIn("NVIDIA, AMD and Intel systems", result.stdout)

    def test_uses_pinned_upstream_physx_sdk(self):
        self.assertIn("NVIDIA-Omniverse/PhysX.git", self.source)
        self.assertIn("ovphysx-0.8.1", self.source)
        self.assertIn("f87feb8a733d81fe168e427656bdcc11be104187", self.source)
        self.assertIn('EXPECTED_PHYSX_VERSION="5.13.0"', self.source)
        self.assertIn("PxPhysicsVersion.h", self.source)

    def test_always_builds_cpu_and_only_enables_gpu_when_supported(self):
        self.assertIn('GPU_MODE="auto"', self.source)
        self.assertIn("linux-clang-cpu-only", self.source)
        self.assertIn("linux-gcc-cpu-only", self.source)
        self.assertIn('preset_name="linux-clang.flash"', self.source)
        self.assertIn('preset_name="linux-clang-cpu-only.flash"', self.source)
        self.assertIn('preset_name="linux-gcc-cpu-only.flash"', self.source)
        self.assertIn("strips the suffix before asking Packman", self.source)
        self.assertIn("PX_GENERATE_GPU_PROJECTS", self.source)
        self.assertIn("PX_SCALAR_MATH", self.source)
        self.assertIn("Keep PhysX SIMD math enabled", self.source)
        self.assertIn("GPU_READY", self.source)

    def test_cpu_backend_supports_all_display_vendors_and_igpus(self):
        for value in (
            "0x10de", "0x1002", "0x8086",
            'vendor_name="NVIDIA"', 'vendor_name="AMD"', 'vendor_name="Intel"',
            "PCI class 0x03; includes iGPU and dGPU",
            "PhysX CPU simulation is independent of this graphics-vendor inventory",
            "PhysX GPU simulation in this upstream SDK is NVIDIA CUDA-only",
            "NVIDIA, AMD and Intel systems, including iGPU-only systems",
        ):
            self.assertIn(value, self.source)

    def test_diagnostic_enumerates_nvidia_amd_intel_and_igpu_pci_devices(self):
        devices = (
            ("0000:00:02.0", "0x8086", "0x030000"),  # Typical Intel iGPU slot
            ("0000:03:00.0", "0x1002", "0x030000"),  # AMD display controller
            ("0000:01:00.0", "0x10de", "0x030200"),  # NVIDIA 3D controller
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for address, vendor, device_class in devices:
                device = root / address
                device.mkdir()
                (device / "vendor").write_text(vendor, encoding="utf-8")
                (device / "class").write_text(device_class, encoding="utf-8")

            environment = os.environ.copy()
            environment["FLASH_PHYSX_PCI_DEVICES_PATH"] = str(root)
            result = subprocess.run(
                ["bash", str(SCRIPT), "--diagnose"],
                capture_output=True,
                text=True,
                env=environment,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0000:00:02.0 | Intel", result.stdout)
        self.assertIn("0000:03:00.0 | AMD", result.stdout)
        self.assertIn("0000:01:00.0 | NVIDIA", result.stdout)
        self.assertIn("includes iGPU and dGPU", result.stdout)

    def test_gpu_backend_does_not_claim_amd_or_intel_compute(self):
        self.assertIn("not a generic Vulkan", self.source)
        self.assertIn("AMD/Intel GPU compute is not provided", self.source)
        self.assertIn("detect_all_gpus", self.source)

    def test_gpu_build_is_gated_by_cuda_driver_and_volta_or_newer(self):
        self.assertIn('version_ge "$driver_cuda" "12.8"', self.source)
        self.assertIn('version_ge "$nvcc_version" "12.8"', self.source)
        self.assertIn('((a[1] + 0) >= 7)', self.source)
        self.assertIn("--query-gpu=compute_cap", self.source)
        self.assertIn('CUDA_COMPILER="${CUDACXX:-nvcc}"', self.source)
        self.assertIn('export CUDACXX="$CUDA_COMPILER"', self.source)
        self.assertIn("PHYSX_GPU_DEVICE", self.source)

    def test_install_is_user_local_and_has_verification(self):
        self.assertIn('$HOME/.local/opt/flash-physx', self.source)
        self.assertIn("FLASH-PHYSX-METADATA.txt", self.source)
        self.assertIn("PxPhysicsAPI.h", self.source)
        self.assertIn("*PhysXFoundation*", self.source)
        self.assertIn("write_environment", self.source)

    def test_apt_waits_for_lock_and_does_not_upgrade_or_delete_locks(self):
        self.assertIn("APT_LOCK_TIMEOUT=600", self.source)
        self.assertIn("PCI_DEVICES_PATH", self.source)
        self.assertIn("DPkg::Lock::Timeout=$APT_LOCK_TIMEOUT", self.source)
        self.assertIn("sudo env DEBIAN_FRONTEND=noninteractive apt-get", self.source)
        self.assertNotIn("apt-get upgrade", self.source)
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)
        self.assertNotIn("fuser -k", self.source)

    def test_apt_lists_lock_contention_is_retried_until_update_succeeds(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            count_file = root / "apt-attempts"

            sudo = fake_bin / "sudo"
            sudo.write_text(
                "#!/bin/sh\n"
                'if [ "${1:-}" = "-v" ]; then exit 0; fi\n'
                'exec "$@"\n',
                encoding="utf-8",
            )
            sudo.chmod(0o755)

            apt_get = fake_bin / "apt-get"
            apt_get.write_text(
                "#!/usr/bin/env bash\n"
                'count=0\n'
                '[[ -f "$FLASH_APT_TEST_COUNT_FILE" ]] && read -r count < "$FLASH_APT_TEST_COUNT_FILE"\n'
                'count=$((count + 1))\n'
                'printf "%s\\n" "$count" > "$FLASH_APT_TEST_COUNT_FILE"\n'
                'if (( count == 1 )); then\n'
                '  printf "%s\\n" "E: Could not get lock /var/lib/apt/lists/lock. It is held by process 123 (apt-get)" "E: Unable to lock directory /var/lib/apt/lists/" >&2\n'
                '  exit 100\n'
                'fi\n'
                'printf "%s\\n" "APT_UPDATE_SUCCEEDED"\n',
                encoding="utf-8",
            )
            apt_get.chmod(0o755)

            environment = os.environ.copy()
            environment["PATH"] = f"{fake_bin}{os.pathsep}{environment['PATH']}"
            environment["FLASH_APT_TEST_COUNT_FILE"] = str(count_file)

            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1" --help >/dev/null; apt_update_with_lock_retry 10 1',
                    "physx-test",
                    str(SCRIPT),
                ],
                capture_output=True,
                text=True,
                env=environment,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("APT lists lock is busy", result.stderr)
            self.assertIn("APT_UPDATE_SUCCEEDED", result.stdout)
            self.assertEqual(count_file.read_text(encoding="utf-8").strip(), "2")

    def test_skips_apt_when_all_build_dependencies_are_already_installed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            calls = root / "commands.log"

            dpkg_query = fake_bin / "dpkg-query"
            dpkg_query.write_text(
                "\n".join(["#!/bin/sh", "printf 'installed\\n'", ""]),
                encoding="utf-8",
            )
            dpkg_query.chmod(0o755)

            for command in ("sudo", "apt-get"):
                executable = fake_bin / command
                executable.write_text(
                    "\n".join([
                        "#!/bin/sh",
                        'printf "%s\\n" "$0 $*" >> "$FLASH_APT_TEST_CALLS"',
                        "exit 99",
                        "",
                    ]),
                    encoding="utf-8",
                )
                executable.chmod(0o755)

            environment = os.environ.copy()
            environment["PATH"] = f"{fake_bin}{os.pathsep}{environment['PATH']}"
            environment["FLASH_APT_TEST_CALLS"] = str(calls)

            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1" --help >/dev/null; install_dependencies',
                    "physx-test",
                    str(SCRIPT),
                ],
                capture_output=True,
                text=True,
                env=environment,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("already installed; skipping APT", result.stdout)
            self.assertFalse(calls.exists(), "APT must not be invoked when all dependencies are installed")

    def test_apt_lock_timeout_reports_the_owner_process(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()

            sudo = fake_bin / "sudo"
            sudo.write_text(
                "\n".join([
                    "#!/bin/sh",
                    'if [ "\${1:-}" = "-v" ]; then exit 0; fi',
                    'exec "$@"',
                    "",
                ]),
                encoding="utf-8",
            )
            sudo.chmod(0o755)

            apt_get = fake_bin / "apt-get"
            apt_get.write_text(
                "\n".join([
                    "#!/bin/sh",
                    'printf "%s\\n" "E: Could not get lock /var/lib/apt/lists/lock. It is held by process 1391754 (apt-get)" "E: Unable to lock directory /var/lib/apt/lists/" >&2',
                    "exit 100",
                    "",
                ]),
                encoding="utf-8",
            )
            apt_get.chmod(0o755)

            fake_ps = fake_bin / "ps"
            fake_ps.write_text(
                "\n".join([
                    "#!/bin/sh",
                    "printf '%s\\n' '1391754 1 S 10:00 0.0 0.1 apt-get update'",
                    "",
                ]),
                encoding="utf-8",
            )
            fake_ps.chmod(0o755)

            environment = os.environ.copy()
            environment["PATH"] = f"{fake_bin}{os.pathsep}{environment['PATH']}"

            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1" --help >/dev/null; apt_update_with_lock_retry 1 1',
                    "physx-test",
                    str(SCRIPT),
                ],
                capture_output=True,
                text=True,
                env=environment,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("APT lists lock remained busy", result.stderr)
            self.assertIn("1391754 1 S 10:00", result.stderr)

    def test_does_not_replace_nvidia_drivers_or_modify_hardware_policy(self):
        for forbidden in (
            "apt-get install -y nvidia-driver",
            "modprobe -r",
            "rmmod ",
            "nvidia-smi -pm 1",
            "nvidia-smi -pl",
            "nvidia-smi -ac",
            "update-grub",
            "grub-mkconfig",
            "systemctl restart display-manager",
        ):
            self.assertNotIn(forbidden, self.source)

    def test_downloaded_source_is_validated_and_gpu_library_is_checked(self):
        self.assertIn('fetch --quiet --depth 1 origin "refs/tags/$UPSTREAM_TAG"', self.source)
        self.assertIn('[[ "$current" == "$UPSTREAM_COMMIT" ]]', self.source)
        self.assertIn("*PhysXGpu*.so*", self.source)
        self.assertIn("GPU support is not being reported as installed", self.source)

    def test_no_privileged_curl_pipe(self):
        self.assertNotIn("curl | sudo bash", self.source)
        self.assertNotIn("curl -fsSL | sudo", self.source)

    def test_no_automatic_reboot_or_driver_reload(self):
        self.assertIn("No automatic reboot will be performed", self.source)
        self.assertIn("No NVIDIA driver, kernel module", self.source)


if __name__ == "__main__":
    unittest.main()
