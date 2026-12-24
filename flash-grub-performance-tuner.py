#!/usr/bin/env python3
"""FLASH GRUB Performance Tuner for Kali Linux and Debian-family systems."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

SCRIPT_MARKER = "FLASH_GRUB_PERFORMANCE_TUNER_V1"
GRUB_FILE = Path("/etc/default/grub")
BACKUP_DIR = Path("/var/backups/flash-grub-performance-tuner")
DEFAULT_TIMEOUT = 2
MIN_TIMEOUT = 1
MAX_TIMEOUT = 10
STATE_FILE = "state.json"
SNAPSHOT_FILE = "grub.original"

_ASSIGNMENT_PATTERNS = {
    "GRUB_TIMEOUT_STYLE": re.compile(r"^(?P<prefix>[ \t]*(?:export[ \t]+)?)GRUB_TIMEOUT_STYLE[ \t]*=(?P<value>.*)$"),
    "GRUB_TIMEOUT": re.compile(r"^(?P<prefix>[ \t]*(?:export[ \t]+)?)GRUB_TIMEOUT[ \t]*=(?P<value>.*)$"),
}

UpdateGrub = Callable[[], tuple[bool, str]]


def validate_timeout(timeout: int) -> None:
    if isinstance(timeout, bool) or not isinstance(timeout, int):
        raise ValueError("GRUB timeout must be an integer.")
    if not MIN_TIMEOUT <= timeout <= MAX_TIMEOUT:
        raise ValueError(f"GRUB timeout must be between {MIN_TIMEOUT} and {MAX_TIMEOUT} seconds.")


def update_grub_defaults_text(source: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Set only the GRUB menu visibility and timeout, preserving other settings."""
    validate_timeout(timeout)
    replacements = {
        "GRUB_TIMEOUT_STYLE": '"menu"',
        "GRUB_TIMEOUT": str(timeout),
    }
    found = {name: False for name in replacements}
    output: list[str] = []

    for line in source.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        replaced = False
        for name, pattern in _ASSIGNMENT_PATTERNS.items():
            match = pattern.match(body)
            if match:
                output.append(f"{match.group('prefix')}{name}={replacements[name]}{ending}")
                found[name] = True
                replaced = True
                break
        if not replaced:
            output.append(line)

    result = "".join(output)
    if result and not result.endswith(("\n", "\r")):
        result += "\n"
    for name in replacements:
        if not found[name]:
            result += f"{name}={replacements[name]}\n"
    return result


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_backup_state(backup_dir: Path, config_path: Path) -> dict:
    if backup_dir.is_symlink() or not backup_dir.is_dir():
        raise RuntimeError(f"FLASH backup directory is missing or unsafe: {backup_dir}")
    state_path = backup_dir / STATE_FILE
    snapshot_path = backup_dir / SNAPSHOT_FILE
    if state_path.is_symlink() or snapshot_path.is_symlink():
        raise RuntimeError("FLASH backup contains a symbolic link; refusing to use it.")
    if not state_path.is_file() or not snapshot_path.is_file():
        raise RuntimeError("FLASH backup is incomplete or unrecognized; no files were changed.")
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read FLASH backup state: {exc}") from exc
    if state.get("marker") != SCRIPT_MARKER or state.get("version") != 1:
        raise RuntimeError("FLASH backup identity/version check failed; no files were changed.")
    if state.get("config_path") != str(config_path):
        raise RuntimeError("FLASH backup belongs to a different GRUB config path; refusing to restore it.")
    if sha256_file(snapshot_path) != state.get("sha256"):
        raise RuntimeError("FLASH backup checksum mismatch; refusing to use a damaged snapshot.")
    return state


def _atomic_write(path: Path, data: bytes, mode: int, uid: int, gid: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.flash-", dir=str(path.parent))
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary_path, mode)
        if os.geteuid() == 0:
            os.chown(temporary_path, uid, gid)
        os.replace(temporary_path, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def _validate_grub_syntax(path: Path) -> None:
    result = subprocess.run(["/bin/sh", "-n", str(path)], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"GRUB defaults shell-syntax validation failed: {detail or 'unknown syntax error'}")


def _create_or_validate_backup(config_path: Path, backup_dir: Path) -> None:
    if backup_dir.is_symlink():
        raise RuntimeError(f"Refusing symbolic-link backup directory: {backup_dir}")
    if backup_dir.exists():
        _read_backup_state(backup_dir, config_path)
        return

    backup_dir.mkdir(mode=0o700, parents=False)
    os.chmod(backup_dir, 0o700)
    snapshot_path = backup_dir / SNAPSHOT_FILE
    try:
        shutil.copy2(config_path, snapshot_path, follow_symlinks=False)
        original_stat = config_path.stat(follow_symlinks=False)
        state = {
            "marker": SCRIPT_MARKER,
            "version": 1,
            "config_path": str(config_path),
            "sha256": sha256_file(snapshot_path),
            "mode": stat.S_IMODE(original_stat.st_mode),
            "uid": original_stat.st_uid,
            "gid": original_stat.st_gid,
        }
        state_path = backup_dir / STATE_FILE
        with state_path.open("x", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.chmod(state_path, 0o600)
        os.chmod(snapshot_path, 0o600)
    except Exception:
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise


def _restore_snapshot(config_path: Path, backup_dir: Path, state: dict) -> None:
    snapshot_path = backup_dir / SNAPSHOT_FILE
    data = snapshot_path.read_bytes()
    _atomic_write(config_path, data, int(state["mode"]), int(state["uid"]), int(state["gid"]))


def _check_config_path(config_path: Path) -> None:
    if config_path.is_symlink():
        raise RuntimeError(f"Refusing to edit a symbolic-link GRUB config: {config_path}")
    if not config_path.is_file():
        raise RuntimeError(f"GRUB defaults file does not exist or is not a regular file: {config_path}")


def _default_update_grub() -> tuple[bool, str]:
    if shutil.which("update-grub") is None:
        return False, "update-grub was not found. Install/configure Kali's GRUB utilities first."
    result = subprocess.run(["update-grub"], capture_output=True, text=True, check=False)
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, output


def apply_config(
    config_path: Path,
    backup_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    update_grub: UpdateGrub = _default_update_grub,
) -> None:
    """Apply the reversible settings. The caller is responsible for root/OS checks."""
    validate_timeout(timeout)
    _check_config_path(config_path)
    _create_or_validate_backup(config_path, backup_dir)
    state = _read_backup_state(backup_dir, config_path)

    try:
        original_text = config_path.read_text(encoding="utf-8")
        updated_text = update_grub_defaults_text(original_text, timeout)
        current_stat = config_path.stat(follow_symlinks=False)
        _atomic_write(
            config_path,
            updated_text.encode("utf-8"),
            stat.S_IMODE(current_stat.st_mode),
            current_stat.st_uid,
            current_stat.st_gid,
        )
        _validate_grub_syntax(config_path)
    except Exception:
        _restore_snapshot(config_path, backup_dir, state)
        raise

    succeeded, output = update_grub()
    if not succeeded:
        _restore_snapshot(config_path, backup_dir, state)
        restored, restore_output = update_grub()
        suffix = "Original GRUB config was restored."
        if not restored:
            suffix += f" Regenerating the original GRUB menu also failed: {restore_output}"
        raise RuntimeError(f"update-grub failed: {output or 'no diagnostic output'}. {suffix}")


def rollback_config(
    config_path: Path,
    backup_dir: Path,
    update_grub: UpdateGrub = _default_update_grub,
) -> None:
    """Restore the first pre-FLASH snapshot and regenerate GRUB."""
    state = _read_backup_state(backup_dir, config_path)
    _restore_snapshot(config_path, backup_dir, state)
    _validate_grub_syntax(config_path)
    succeeded, output = update_grub()
    if not succeeded:
        raise RuntimeError(
            "The original /etc/default/grub has been restored, but update-grub failed. "
            f"The verified FLASH backup was retained for inspection. {output}"
        )
    shutil.rmtree(backup_dir)


def parse_grub_value(source: str, name: str) -> str | None:
    pattern = _ASSIGNMENT_PATTERNS.get(name)
    if pattern is None:
        raise ValueError(f"Unsupported GRUB setting: {name}")
    value = None
    for line in source.splitlines():
        match = pattern.match(line)
        if match:
            value = match.group("value").strip()
    return value


def read_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def require_supported_os() -> None:
    info = read_os_release()
    identifiers = {info.get("ID", "").lower(), *info.get("ID_LIKE", "").lower().split()}
    if not identifiers.intersection({"kali", "debian", "ubuntu"}):
        detected = info.get("PRETTY_NAME", "unknown distribution")
        raise RuntimeError(f"Kali Linux or a Debian-family distribution is required. Detected: {detected}.")


def require_root() -> None:
    if os.geteuid() != 0:
        raise RuntimeError("Administrator privileges are required. Run with sudo.")


def show_status() -> None:
    _check_config_path(GRUB_FILE)
    text = GRUB_FILE.read_text(encoding="utf-8")
    print("FLASH // GRUB Performance Tuner")
    print(f"GRUB config: {GRUB_FILE}")
    print(f"GRUB_TIMEOUT_STYLE: {parse_grub_value(text, 'GRUB_TIMEOUT_STYLE') or '(unset)'}")
    print(f"GRUB_TIMEOUT: {parse_grub_value(text, 'GRUB_TIMEOUT') or '(unset)'}")
    print("Recovery entries: preserved (GRUB_DISABLE_RECOVERY is not modified)")
    print("Kernel command line: preserved (GRUB_CMDLINE_LINUX* is not modified)")
    print(f"FLASH backup: {'present' if BACKUP_DIR.exists() else 'not present'}")
    try:
        print(f"Running kernel cmdline: {Path('/proc/cmdline').read_text(encoding='utf-8').strip()}")
    except OSError:
        pass


def show_dry_run(timeout: int) -> None:
    _check_config_path(GRUB_FILE)
    original = GRUB_FILE.read_text(encoding="utf-8")
    updated = update_grub_defaults_text(original, timeout)
    print("FLASH // GRUB Performance Tuner — dry run")
    print(f"Would set GRUB_TIMEOUT_STYLE=menu and GRUB_TIMEOUT={timeout}.")
    print("GRUB_CMDLINE_LINUX_DEFAULT, GRUB_CMDLINE_LINUX and recovery settings remain unchanged.")
    if original == updated:
        print("No file changes are needed.")
    else:
        print("--- proposed /etc/default/grub ---")
        print(updated, end="" if updated.endswith("\n") else "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Safely reduce Kali's GRUB menu wait while preserving recovery and kernel settings."
    )
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true", help="Back up GRUB and apply the two-second menu profile.")
    actions.add_argument("--rollback", action="store_true", help="Restore the original GRUB configuration.")
    actions.add_argument("--status", action="store_true", help="Show current GRUB settings (default action).")
    actions.add_argument("--dry-run", action="store_true", help="Preview the proposed settings without modifying files.")
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help=f"Menu wait for --apply/--dry-run ({MIN_TIMEOUT}-{MAX_TIMEOUT}; default {DEFAULT_TIMEOUT}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.dry_run:
            show_dry_run(args.timeout)
            return 0
        if args.apply:
            require_root()
            require_supported_os()
            apply_config(GRUB_FILE, BACKUP_DIR, args.timeout)
            print("[FLASH][OK] GRUB menu profile applied and update-grub completed.")
            print(f"[FLASH][INFO] Menu remains visible for {args.timeout} second(s); recovery entries are retained.")
            print("[FLASH][INFO] Reboot to use the updated boot menu. No reboot was initiated.")
            print("Rollback: sudo flash-grub-performance-tuner --rollback")
            return 0
        if args.rollback:
            require_root()
            require_supported_os()
            rollback_config(GRUB_FILE, BACKUP_DIR)
            print("[FLASH][OK] Original GRUB configuration restored and update-grub completed.")
            return 0
        show_status()
        return 0
    except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
