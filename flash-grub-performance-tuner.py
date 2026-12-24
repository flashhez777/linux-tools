#!/usr/bin/env python3
"""FLASH GRUB Performance Tuner for Kali Linux and Debian-family systems."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

SCRIPT_MARKER = "FLASH_GRUB_PERFORMANCE_TUNER_V3"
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
_CMDLINE_PATTERN = re.compile(r"^(?P<prefix>[ \t]*(?:export[ \t]+)?)GRUB_CMDLINE_LINUX_DEFAULT[ \t]*=(?P<value>.*)$")
PROFILES = ("balanced", "gaming", "latency", "throughput")

UpdateGrub = Callable[[], tuple[bool, str]]


def validate_timeout(timeout: int) -> None:
    if isinstance(timeout, bool) or not isinstance(timeout, int):
        raise ValueError("GRUB timeout must be an integer.")
    if not MIN_TIMEOUT <= timeout <= MAX_TIMEOUT:
        raise ValueError(f"GRUB timeout must be between {MIN_TIMEOUT} and {MAX_TIMEOUT} seconds.")


def update_grub_defaults_text(source: str, timeout: int = DEFAULT_TIMEOUT, kernel_args: list[str] | None = None) -> str:
    """Set the menu profile and append validated, capability-approved kernel arguments."""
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
    if kernel_args:
        result = append_kernel_arguments(result, kernel_args)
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
    if state.get("marker") not in {"FLASH_GRUB_PERFORMANCE_TUNER_V1", "FLASH_GRUB_PERFORMANCE_TUNER_V2", SCRIPT_MARKER} or state.get("version") != 1:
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
    kernel_args: list[str] | None = None,
) -> None:
    """Apply the reversible settings. The caller is responsible for root/OS checks."""
    validate_timeout(timeout)
    _check_config_path(config_path)
    _create_or_validate_backup(config_path, backup_dir)
    state = _read_backup_state(backup_dir, config_path)

    try:
        original_text = config_path.read_text(encoding="utf-8")
        updated_text = update_grub_defaults_text(original_text, timeout, kernel_args)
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
    if name == "GRUB_CMDLINE_LINUX_DEFAULT":
        pattern = _CMDLINE_PATTERN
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



PCI_VENDORS = {
    "0x8086": "Intel",
    "0x1002": "AMD",
    "0x10de": "NVIDIA",
}


def _optional_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _meminfo_number(contents: str, key: str) -> int:
    for line in contents.splitlines():
        if line.startswith(key + ":"):
            parts = line.split()
            if len(parts) >= 2:
                try:
                    return max(0, int(parts[1]))
                except ValueError:
                    return 0
    return 0




def _kernel_arg_key(argument: str) -> str:
    return argument.split("=", 1)[0]


def _skip_balanced_shell_construct(text: str, start: int, opening: str, closing: str) -> int:
    """Return the index after a balanced shell expansion; never evaluate its contents."""
    depth = 1
    quote = ""
    escaped = False
    index = start + 1
    while index < len(text):
        char = text[index]
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif quote:
            if char == quote:
                quote = ""
        elif char in {"'", '"'}:
            quote = char
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    raise ValueError("Unterminated shell expansion in GRUB_CMDLINE_LINUX_DEFAULT.")


def _skip_backtick_expansion(text: str, start: int) -> int:
    index = start + 1
    tick = chr(96)
    index = start + 1
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == tick:
            return index + 1
        index += 1
    raise ValueError("Unterminated backtick expansion in GRUB_CMDLINE_LINUX_DEFAULT.")


def _strip_shell_expansions(text: str) -> str:
    """Remove dynamic shell expressions from a quoted value for static conflict checks."""
    output: list[str] = []
    index = 0
    tick = chr(96)
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            output.append(text[index:index + 2])
            index += 2
            continue
        if char == tick:
            index = _skip_backtick_expansion(text, index)
            output.append(" ")
            continue
        if char == "$" and index + 1 < len(text):
            next_char = text[index + 1]
            if next_char == "{":
                index = _skip_balanced_shell_construct(text, index + 1, "{", "}")
                output.append(" ")
                continue
            if next_char == "(":
                index = _skip_balanced_shell_construct(text, index + 1, "(", ")")
                output.append(" ")
                continue
            if re.match(r"[A-Za-z_]", next_char):
                index += 2
                while index < len(text) and re.match(r"[A-Za-z0-9_]", text[index]):
                    index += 1
                output.append(" ")
                continue
        output.append(char)
        index += 1
    return "".join(output)


def _outer_quoted_value(value: str) -> tuple[str, str, str, str] | None:
    """Return leading whitespace, quote, body and trailing comment for one quoted value."""
    leading_length = len(value) - len(value.lstrip())
    leading = value[:leading_length]
    trimmed = value[leading_length:]
    if not trimmed or trimmed[0] not in {"'", '"'}:
        return None
    quote = trimmed[0]
    index = 1
    tick = chr(96)
    if quote == "'":
        closing = trimmed.find("'", index)
        if closing < 0:
            raise ValueError("Unterminated single-quoted GRUB command-line value.")
    else:
        closing = -1
        while index < len(trimmed):
            char = trimmed[index]
            if char == "\\":
                index += 2
                continue
            if char == "$" and index + 1 < len(trimmed):
                if trimmed[index + 1] == "{":
                    index = _skip_balanced_shell_construct(trimmed, index + 1, "{", "}")
                    continue
                if trimmed[index + 1] == "(":
                    index = _skip_balanced_shell_construct(trimmed, index + 1, "(", ")")
                    continue
            if char == tick:
                index = _skip_backtick_expansion(trimmed, index)
                continue
            if char == '"':
                closing = index
                break
            index += 1
        if closing < 0:
            raise ValueError("Unterminated double-quoted GRUB command-line value.")
    suffix = trimmed[closing + 1:]
    if suffix.strip() and not suffix.lstrip().startswith("#"):
        raise ValueError(
            "GRUB_CMDLINE_LINUX_DEFAULT has shell syntax after its quoted value; refusing to rewrite it."
        )
    return leading, quote, trimmed[1:closing], suffix


def _skip_balanced_shell_construct(text: str, start: int, opening: str, closing: str) -> int:
    """Return the index after a balanced shell expansion; never evaluate its contents."""
    depth = 1
    quote = ""
    escaped = False
    index = start + 1
    while index < len(text):
        char = text[index]
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif quote:
            if char == quote:
                quote = ""
        elif char in {"'", '"'}:
            quote = char
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    raise ValueError("Unterminated shell expansion in GRUB_CMDLINE_LINUX_DEFAULT.")


def _skip_backtick_expansion(text: str, start: int) -> int:
    tick = chr(96)
    index = start + 1
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == tick:
            return index + 1
        index += 1
    raise ValueError("Unterminated backtick expansion in GRUB_CMDLINE_LINUX_DEFAULT.")


def _strip_shell_expansions(text: str) -> str:
    """Remove dynamic shell expressions from a quoted value for static conflict checks."""
    output: list[str] = []
    index = 0
    tick = chr(96)
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            output.append(text[index:index + 2])
            index += 2
            continue
        if char == tick:
            index = _skip_backtick_expansion(text, index)
            output.append(" ")
            continue
        if char == "$" and index + 1 < len(text):
            next_char = text[index + 1]
            if next_char == "{":
                index = _skip_balanced_shell_construct(text, index + 1, "{", "}")
                output.append(" ")
                continue
            if next_char == "(":
                index = _skip_balanced_shell_construct(text, index + 1, "(", ")")
                output.append(" ")
                continue
            if re.match(r"[A-Za-z_]", next_char):
                index += 2
                while index < len(text) and re.match(r"[A-Za-z0-9_]", text[index]):
                    index += 1
                output.append(" ")
                continue
        output.append(char)
        index += 1
    return "".join(output)


def _outer_quoted_value(value: str) -> tuple[str, str, str, str] | None:
    """Return leading whitespace, quote, body and trailing comment for one quoted value."""
    leading_length = len(value) - len(value.lstrip())
    leading = value[:leading_length]
    trimmed = value[leading_length:]
    if not trimmed or trimmed[0] not in {"'", '"'}:
        return None
    quote = trimmed[0]
    index = 1
    tick = chr(96)
    if quote == "'":
        closing = trimmed.find("'", index)
        if closing < 0:
            raise ValueError("Unterminated single-quoted GRUB command-line value.")
    else:
        closing = -1
        while index < len(trimmed):
            char = trimmed[index]
            if char == "\\":
                index += 2
                continue
            if char == "$" and index + 1 < len(trimmed):
                if trimmed[index + 1] == "{":
                    index = _skip_balanced_shell_construct(trimmed, index + 1, "{", "}")
                    continue
                if trimmed[index + 1] == "(":
                    index = _skip_balanced_shell_construct(trimmed, index + 1, "(", ")")
                    continue
            if char == tick:
                index = _skip_backtick_expansion(trimmed, index)
                continue
            if char == '"':
                closing = index
                break
            index += 1
        if closing < 0:
            raise ValueError("Unterminated double-quoted GRUB command-line value.")
    suffix = trimmed[closing + 1:]
    if suffix.strip() and not suffix.lstrip().startswith("#"):
        raise ValueError(
            "GRUB_CMDLINE_LINUX_DEFAULT has shell syntax after its quoted value; refusing to rewrite it."
        )
    return leading, quote, trimmed[1:closing], suffix


def _parse_grub_cmdline_value(value: str) -> list[str]:
    """Read static kernel arguments without evaluating a quoted shell expression."""
    quoted = _outer_quoted_value(value)
    if quoted:
        _, quote, body, _ = quoted
        static_body = body if quote == "'" else _strip_shell_expansions(body)
        return static_body.split()
    if "$" in value or chr(96) in value:
        raise ValueError(
            "Unquoted shell expansion in GRUB_CMDLINE_LINUX_DEFAULT is unsupported; "
            "quote the complete value with double quotes so FLASH can preserve it safely."
        )
    try:
        words = shlex.split(value, comments=True, posix=True)
    except ValueError as exc:
        raise ValueError(f"Cannot safely parse GRUB_CMDLINE_LINUX_DEFAULT: {exc}") from exc
    if len(words) > 1:
        raise ValueError(
            "GRUB_CMDLINE_LINUX_DEFAULT must be one quoted command-line string; refusing to alter shell syntax."
        )
    return words[0].split() if words else []

def _cmdline_args_from_grub(source: str) -> list[str]:
    value = parse_grub_value(source, "GRUB_CMDLINE_LINUX_DEFAULT")
    return _parse_grub_cmdline_value(value) if value is not None else []


def append_kernel_arguments(source: str, arguments: list[str]) -> str:
    """Append validated args while preserving quoted variable/command expansions verbatim."""
    if not arguments:
        return source
    for argument in arguments:
        if not isinstance(argument, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.=:+,-]*", argument):
            raise ValueError(f"Unsafe or invalid kernel command-line argument: {argument!r}")

    lines = source.splitlines(keepends=True)
    matches = [
        (index, _CMDLINE_PATTERN.match(line.rstrip("\r\n")), line)
        for index, line in enumerate(lines)
        if _CMDLINE_PATTERN.match(line.rstrip("\r\n"))
    ]
    if matches:
        index, match, original_line = matches[-1]
        assert match is not None
        raw_value = match.group("value")
        quoted = _outer_quoted_value(raw_value)
        existing = _parse_grub_cmdline_value(raw_value)
        combined = list(existing)
        additions: list[str] = []
        for argument in arguments:
            key = _kernel_arg_key(argument)
            same_key = [item for item in combined if _kernel_arg_key(item) == key]
            if argument in combined:
                continue
            if same_key:
                raise ValueError(
                    f"GRUB already sets {same_key[-1]}; refusing to override it with {argument}. "
                    "Review the existing kernel argument or roll back the FLASH profile first."
                )
            combined.append(argument)
            additions.append(argument)
        if not additions:
            return source

        ending = original_line[len(original_line.rstrip("\r\n")):]
        if quoted:
            leading, quote, body, suffix = quoted
            separator = "" if not body or body[-1].isspace() else " "
            updated_value = f"{leading}{quote}{body}{separator}{' '.join(additions)}{quote}{suffix}"
        else:
            updated_value = shlex.quote(" ".join(combined))
        lines[index] = (
            f"{match.group('prefix')}GRUB_CMDLINE_LINUX_DEFAULT={updated_value}{ending}"
        )
        return "".join(lines)

    result = source
    if result and not result.endswith(("\n", "\r")):
        result += "\n"
    result += f"GRUB_CMDLINE_LINUX_DEFAULT={shlex.quote(' '.join(arguments))}\n"
    return result

def _read_kernel_config(config_path: Path | None = None) -> tuple[str, str]:
    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(config_path)
    else:
        release = _optional_text(Path("/proc/sys/kernel/osrelease"))
        if release:
            candidates.append(Path("/boot") / f"config-{release}")
        candidates.append(Path("/proc/config.gz"))

    for candidate in candidates:
        try:
            if candidate.name.endswith(".gz"):
                with gzip.open(candidate, "rt", encoding="utf-8", errors="replace") as handle:
                    return handle.read(), str(candidate)
            return candidate.read_text(encoding="utf-8", errors="replace"), str(candidate)
        except OSError:
            continue
    return "", "not exposed"


def _kernel_config_value(contents: str, name: str) -> str | None:
    assignment = f"CONFIG_{name}="
    unset = f"# CONFIG_{name} is not set"
    for line in contents.splitlines():
        if line.startswith(assignment):
            return line[len(assignment):].strip()
        if line.strip() == unset:
            return "n"
    return None


def _kernel_config_enabled(contents: str, name: str) -> bool:
    return _kernel_config_value(contents, name) in {"y", "1"}


def _preemption_model(contents: str) -> str:
    if _kernel_config_enabled(contents, "PREEMPT_RT"):
        return "PREEMPT_RT"
    if _kernel_config_enabled(contents, "PREEMPT"):
        return "full"
    if _kernel_config_enabled(contents, "PREEMPT_LAZY"):
        return "lazy"
    if _kernel_config_enabled(contents, "PREEMPT_VOLUNTARY"):
        return "voluntary"
    if _kernel_config_enabled(contents, "PREEMPT_NONE"):
        return "none"
    return "unavailable"


def plan_kernel_profile(
    profile: str,
    hardware: dict[str, object],
    kernel_config: str,
    existing_args: list[str],
) -> dict[str, list[str]]:
    """Build a conservative boot profile using only controls exposed by this machine."""
    if profile not in PROFILES:
        raise ValueError(f"Unsupported performance profile: {profile}")

    arguments: list[str] = []
    notes: list[str] = []
    if profile == "balanced":
        notes.append("Balanced profile leaves kernel boot parameters unchanged.")
        return {"arguments": arguments, "notes": notes}

    cpu = hardware.get("cpu", {})
    if not isinstance(cpu, dict):
        cpu = {}
    vendor = str(cpu.get("vendor_id", ""))
    policies = cpu.get("policies", [])
    drivers = {
        str(policy.get("driver", "")).lower().replace("_", "-")
        for policy in policies if isinstance(policy, dict)
    } if isinstance(policies, list) else set()
    existing = list(existing_args)

    def already_has(key: str) -> str | None:
        matches = [item for item in existing if _kernel_arg_key(item) == key]
        return matches[-1] if matches else None

    if vendor == "GenuineIntel" and "intel-cpufreq" in drivers:
        current = already_has("intel_pstate")
        if current:
            notes.append(f"Preserving existing Intel P-State choice: {current}.")
        else:
            arguments.append("intel_pstate=active")
            notes.append(
                "Intel P-State is currently exposed through its passive intel_cpufreq driver; "
                "requesting the documented active mode so its performance/EPP policy can manage P-states."
            )
    elif vendor == "AuthenticAMD":
        status = str(cpu.get("amd_pstate_status", "not exposed")).strip().lower()
        amd_driver_present = any(driver.startswith("amd-pstate") for driver in drivers)
        if status in {"passive", "guided"} and amd_driver_present:
            current = already_has("amd_pstate")
            if current:
                notes.append(f"Preserving existing AMD P-State choice: {current}.")
            else:
                arguments.append("amd_pstate=active")
                notes.append(
                    "AMD P-State is already initialized in passive/guided mode; requesting "
                    "the documented active EPP mode."
                )
        elif status == "active":
            notes.append("AMD P-State active mode is already running; no duplicate boot parameter needed.")
        else:
            notes.append("AMD P-State active mode is not proven available; leaving the CPU driver unchanged.")
    elif vendor == "GenuineIntel" and "intel-pstate" in drivers:
        notes.append("Intel P-State active mode is already running; no duplicate boot parameter needed.")
    elif vendor in {"GenuineIntel", "AuthenticAMD"}:
        notes.append("No supported vendor P-State driver mode change was detected; the CPU driver is left unchanged.")

    if profile in {"gaming", "latency"}:
        desired_preempt = "preempt=full"
    elif profile == "throughput":
        desired_preempt = "preempt=none"
    else:
        desired_preempt = ""

    if desired_preempt:
        if _kernel_config_enabled(kernel_config, "PREEMPT_DYNAMIC"):
            current = already_has("preempt")
            if current:
                if current != desired_preempt:
                    notes.append(f"Preserving existing kernel preemption choice: {current}.")
                else:
                    notes.append(f"Kernel preemption is already set to {desired_preempt}.")
            else:
                arguments.append(desired_preempt)
                notes.append(
                    f"Kernel config exposes PREEMPT_DYNAMIC; selecting {desired_preempt.split('=', 1)[1]} "
                    "preemption for this profile."
                )
        else:
            notes.append(
                "PREEMPT_DYNAMIC is not enabled or its kernel config is unavailable; "
                f"skipping {desired_preempt}."
            )

    if profile == "latency":
        if _kernel_config_enabled(kernel_config, "PREEMPT_RT"):
            notes.append("PREEMPT_RT already provides threaded interrupt handling; omitting threadirqs.")
        elif "threadirqs" in existing or "threadirqs" in arguments:
            notes.append("Threaded IRQ handling is already selected.")
        else:
            arguments.append("threadirqs")
            notes.append("Latency profile enables threaded IRQ handlers; device-specific tuning may still be needed.")

    return {"arguments": arguments, "notes": notes}


def _host_profile_plan(profile: str) -> tuple[dict[str, object], dict[str, list[str]]]:
    hardware = collect_hardware_report()
    kernel_config, _ = _read_kernel_config()
    existing_args = str(hardware.get("kernel", {}).get("cmdline", "")).split()
    if GRUB_FILE.is_file():
        existing_args.extend(_cmdline_args_from_grub(GRUB_FILE.read_text(encoding="utf-8")))
    plan = plan_kernel_profile(profile, hardware, kernel_config, existing_args)
    return hardware, plan


def _read_policy_inventory(cpu_root: Path) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for policy in sorted((cpu_root / "cpufreq").glob("policy*")):
        if not policy.is_dir():
            continue
        result.append({
            "name": policy.name,
            "driver": _optional_text(policy / "scaling_driver", "unavailable"),
            "governor": _optional_text(policy / "scaling_governor", "unavailable"),
            "available_governors": _optional_text(policy / "scaling_available_governors", "unavailable"),
            "epp": _optional_text(policy / "energy_performance_preference", "not exposed"),
            "available_epp": _optional_text(policy / "energy_performance_available_preferences", "not exposed"),
            "minimum_khz": _optional_text(policy / "scaling_min_freq", "unavailable"),
            "maximum_khz": _optional_text(policy / "scaling_max_freq", "unavailable"),
        })
    return result


def _read_gpu_inventory(drm_root: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    seen_devices: set[str] = set()
    for card in sorted(drm_root.glob("card*")):
        if not re.fullmatch(r"card[0-9]+", card.name):
            continue
        device_path = card / "device"
        vendor_id = _optional_text(device_path / "vendor").lower()
        if vendor_id not in PCI_VENDORS:
            continue
        device_id = _optional_text(device_path / "device").lower() or "unknown"
        pci_class = _optional_text(device_path / "class").lower() or "unknown"
        try:
            pci_address = device_path.resolve(strict=True).name
        except OSError:
            pci_address = device_id
        if pci_address in seen_devices:
            continue
        seen_devices.add(pci_address)
        try:
            driver = (device_path / "driver").resolve(strict=True).name
        except OSError:
            driver = "unbound"

        def mib(attribute: str) -> int | None:
            raw = _optional_text(device_path / attribute)
            if not raw:
                return None
            try:
                value = int(raw, 0)
            except ValueError:
                return None
            return value // (1024 * 1024) if value >= 0 else None

        vram_total = mib("mem_info_vram_total")
        vram_used = mib("mem_info_vram_used")
        gtt_total = mib("mem_info_gtt_total")
        gtt_used = mib("mem_info_gtt_used")
        vendor = PCI_VENDORS[vendor_id]
        if vram_total is not None and vram_total > 0:
            memory_model = "dedicated VRAM"
        elif vendor == "Intel" or (gtt_total is not None and gtt_total > 0):
            memory_model = "shared system RAM / GTT"
        else:
            memory_model = "driver telemetry unavailable"
        records.append({
            "card": card.name,
            "pci_address": pci_address,
            "vendor": vendor,
            "vendor_id": vendor_id,
            "device_id": device_id,
            "pci_class": pci_class,
            "driver": driver,
            "boot_vga": _optional_text(device_path / "boot_vga", "unknown"),
            "vram_total_mib": vram_total,
            "vram_used_mib": vram_used,
            "gtt_total_mib": gtt_total,
            "gtt_used_mib": gtt_used,
            "memory_model": memory_model,
        })
    return records


def collect_hardware_report(
    cpuinfo_path: Path = Path("/proc/cpuinfo"),
    meminfo_path: Path = Path("/proc/meminfo"),
    cpu_root: Path = Path("/sys/devices/system/cpu"),
    drm_root: Path = Path("/sys/class/drm"),
    dmi_root: Path = Path("/sys/class/dmi/id"),
    thp_root: Path = Path("/sys/kernel/mm/transparent_hugepage"),
    zswap_root: Path = Path("/sys/module/zswap/parameters"),
    kernel_config_path: Path | None = None,
    cmdline_path: Path = Path("/proc/cmdline"),
) -> dict[str, object]:
    """Collect a read-only, serial-free CPU, GPU, memory, kernel and firmware inventory."""
    cpuinfo = _optional_text(cpuinfo_path)
    cpu_values: dict[str, str] = {}
    for line in cpuinfo.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if key in {"vendor_id", "model name", "CPU implementer", "CPU part"} and key not in cpu_values:
            cpu_values[key] = value.strip()

    policies = _read_policy_inventory(cpu_root)
    intel_no_turbo = _optional_text(cpu_root / "intel_pstate/no_turbo")
    generic_boost = _optional_text(cpu_root / "cpufreq/boost")
    if intel_no_turbo in {"0", "1"}:
        boost_allowed: bool | None = intel_no_turbo == "0"
        boost_source = "intel_pstate/no_turbo"
    elif generic_boost in {"0", "1"}:
        boost_allowed = generic_boost == "1"
        boost_source = "cpufreq/boost"
    else:
        boost_allowed = None
        boost_source = "not exposed"
    amd_pstate_status = _optional_text(cpu_root / "amd_pstate/status", "not exposed")
    kernel_config, kernel_config_source = _read_kernel_config(kernel_config_path)
    kernel_release = _optional_text(Path("/proc/sys/kernel/osrelease"), "unavailable")
    kernel_cmdline = _optional_text(cmdline_path)
    preempt_dynamic_value = _kernel_config_value(kernel_config, "PREEMPT_DYNAMIC")
    kernel = {
        "release": kernel_release,
        "config_source": kernel_config_source,
        "preempt_dynamic": None if preempt_dynamic_value is None else preempt_dynamic_value == "y",
        "preempt_model": _preemption_model(kernel_config),
        "cmdline": kernel_cmdline,
    }

    try:
        meminfo = meminfo_path.read_text(encoding="ascii", errors="replace")
    except OSError:
        meminfo = ""
    memory = {
        "total_kib": _meminfo_number(meminfo, "MemTotal"),
        "available_kib": _meminfo_number(meminfo, "MemAvailable"),
        "swap_total_kib": _meminfo_number(meminfo, "SwapTotal"),
        "swap_free_kib": _meminfo_number(meminfo, "SwapFree"),
        "transparent_hugepage": _optional_text(thp_root / "enabled", "not exposed"),
        "zswap_enabled": _optional_text(zswap_root / "enabled", "not exposed"),
    }
    firmware = {
        "system_vendor": _optional_text(dmi_root / "sys_vendor", "unavailable"),
        "product_name": _optional_text(dmi_root / "product_name", "unavailable"),
        "bios_vendor": _optional_text(dmi_root / "bios_vendor", "unavailable"),
        "bios_version": _optional_text(dmi_root / "bios_version", "unavailable"),
        "bios_date": _optional_text(dmi_root / "bios_date", "unavailable"),
        "unlock_note": (
            "GRUB cannot unlock BIOS/UEFI menus, CPU multipliers, voltage controls, "
            "XMP/EXPO or firmware power limits. Those controls require supported firmware "
            "settings and cannot be bypassed by kernel command-line parameters."
        ),
    }
    return {
        "cpu": {
            "vendor_id": cpu_values.get("vendor_id", "unavailable"),
            "model_name": cpu_values.get("model name", "unavailable"),
            "policies": policies,
            "boost_allowed": boost_allowed,
            "boost_source": boost_source,
            "intel_pstate_no_turbo": intel_no_turbo or "not exposed",
            "amd_pstate_status": amd_pstate_status,
        },
        "memory": memory,
        "kernel": kernel,
        "firmware": firmware,
        "gpus": _read_gpu_inventory(drm_root),
    }


def _format_mib(value: object) -> str:
    return f"{value} MiB" if isinstance(value, int) else "not exposed"


def show_hardware_report() -> None:
    report = collect_hardware_report()
    cpu = report["cpu"]
    memory = report["memory"]
    firmware = report["firmware"]
    gpus = report["gpus"]
    kernel = report["kernel"]
    assert isinstance(cpu, dict) and isinstance(memory, dict)
    assert isinstance(firmware, dict) and isinstance(gpus, list) and isinstance(kernel, dict)

    print("FLASH // Hardware-aware boot and performance report")
    print("\\n========== CPU ==========")
    print(f"Processor: {cpu['model_name']}")
    print(f"Vendor: {cpu['vendor_id']}")
    print(f"Hardware boost permission: {cpu['boost_allowed']} ({cpu['boost_source']})")
    print(f"AMD P-State status: {cpu['amd_pstate_status']}")
    print(f"Kernel release: {kernel['release']}")
    print(f"Preemption model: {kernel['preempt_model']} (PREEMPT_DYNAMIC={kernel['preempt_dynamic']})")
    print(f"Kernel config source: {kernel['config_source']}")
    policies = cpu["policies"]
    if policies:
        for policy in policies:
            print(
                f"{policy['name']}: driver={policy['driver']} governor={policy['governor']} "
                f"EPP={policy['epp']} min={policy['minimum_khz']} kHz max={policy['maximum_khz']} kHz"
            )
    else:
        print("CPUFreq policy inventory: unavailable")

    print("\\n========== GPU / iGPU / VRAM ==========")
    if not gpus:
        print("No Intel/AMD/NVIDIA DRM devices were readable.")
    for gpu in gpus:
        print(
            f"{gpu['card']} {gpu['vendor']} PCI {gpu['pci_address']} "
            f"device={gpu['device_id']} driver={gpu['driver']}"
        )
        print(
            f"  memory={gpu['memory_model']} VRAM={_format_mib(gpu['vram_used_mib'])} used / "
            f"{_format_mib(gpu['vram_total_mib'])} total; "
            f"GTT={_format_mib(gpu['gtt_used_mib'])} used / {_format_mib(gpu['gtt_total_mib'])} total"
        )

    print("\\n========== RAM / SWAP ==========")
    print(f"RAM total: {memory['total_kib'] / 1024 / 1024:.2f} GiB")
    print(f"RAM available: {memory['available_kib'] / 1024 / 1024:.2f} GiB")
    print(f"Swap: {memory['swap_total_kib'] / 1024 / 1024:.2f} GiB total; "
          f"{memory['swap_free_kib'] / 1024 / 1024:.2f} GiB free")
    print(f"Transparent huge pages: {memory['transparent_hugepage']}")
    print(f"zswap enabled: {memory['zswap_enabled']}")

    print("\\n========== BIOS / UEFI ==========")
    print(f"System: {firmware['system_vendor']} {firmware['product_name']}")
    print(f"Firmware: {firmware['bios_vendor']} {firmware['bios_version']} ({firmware['bios_date']})")
    print("Serial numbers and system UUIDs are not queried.")
    print(firmware["unlock_note"])

    print("\\n========== FLASH RUNTIME CONTROL ==========")
    if shutil.which("flash-performance-tuner"):
        print("Adaptive CPU/RAM service CLI: installed")
        print("Inspect: sudo flash-performance-tuner status")
        print("Inspect hardware: sudo flash-performance-tuner hardware")
        print("Service: sudo systemctl status flash-performance-tuner")
    else:
        print("Adaptive CPU/RAM service CLI: not installed")
        print("Install the FLASH Unified Performance Suite to enable supported boot-time CPU/RAM tuning.")
    print("GPU boot-time tuning: GRUB cannot create or increase dedicated VRAM.")
    print("Intel iGPU memory is shared system RAM/GTT; firmware stolen-memory reservations are configured in BIOS/UEFI.")
    print("AMD/NVIDIA dedicated VRAM capacity is physical; do not use test-only VRAM limits or deprecated GTT sizing as an upgrade.")
    print("GPU clocks, power limits and fan curves remain vendor-driver/runtime controls and are capability-gated.")
    try:
        _, plan = _host_profile_plan("gaming")
        print("\n========== RECOMMENDED GRUB PROFILE: GAMING ==========")
        print("Proposed parameters: " + (" ".join(plan["arguments"]) if plan["arguments"] else "(no additional safe boot parameters detected)"))
        for note in plan["notes"]:
            print(f"  - {note}")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Profile preview unavailable: {exc}")

def show_status() -> None:
    _check_config_path(GRUB_FILE)
    text = GRUB_FILE.read_text(encoding="utf-8")
    print("FLASH // GRUB Performance Tuner")
    print(f"GRUB config: {GRUB_FILE}")
    print(f"GRUB_TIMEOUT_STYLE: {parse_grub_value(text, 'GRUB_TIMEOUT_STYLE') or '(unset)'}")
    print(f"GRUB_TIMEOUT: {parse_grub_value(text, 'GRUB_TIMEOUT') or '(unset)'}")
    print("Recovery entries: preserved (GRUB_DISABLE_RECOVERY is not modified)")
    print(f"GRUB_CMDLINE_LINUX_DEFAULT: {parse_grub_value(text, 'GRUB_CMDLINE_LINUX_DEFAULT') or '(unset)'}")
    print("GRUB_CMDLINE_LINUX and recovery settings: preserved")
    print(f"FLASH backup: {'present' if BACKUP_DIR.exists() else 'not present'}")
    try:
        print(f"Running kernel cmdline: {Path('/proc/cmdline').read_text(encoding='utf-8').strip()}")
    except OSError:
        pass


def show_dry_run(timeout: int, profile: str = "balanced") -> None:
    _check_config_path(GRUB_FILE)
    original = GRUB_FILE.read_text(encoding="utf-8")
    _, plan = _host_profile_plan(profile)
    updated = update_grub_defaults_text(original, timeout, plan["arguments"])
    print("FLASH // GRUB Performance Tuner — dry run")
    print(f"Would set GRUB_TIMEOUT_STYLE=menu and GRUB_TIMEOUT={timeout}.")
    print(f"Selected hardware-aware profile: {profile}")
    print("Proposed additional kernel arguments: " + (" ".join(plan["arguments"]) if plan["arguments"] else "(none)"))
    for note in plan["notes"]:
        print(f"[FLASH][INFO] {note}")
    print("GRUB_CMDLINE_LINUX and recovery settings remain unchanged.")
    if original == updated:
        print("No file changes are needed.")
    else:
        print("--- proposed /etc/default/grub ---")
        print(updated, end="" if updated.endswith("\n") else "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Apply reversible, hardware-aware GRUB CPU/preemption profiles while preserving recovery settings."
    )
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true", help="Back up GRUB and apply the two-second menu profile.")
    actions.add_argument("--rollback", action="store_true", help="Restore the original GRUB configuration.")
    actions.add_argument("--status", action="store_true", help="Show current GRUB settings (default action).")
    actions.add_argument("--dry-run", action="store_true", help="Preview the proposed settings without modifying files.")
    actions.add_argument("--hardware", action="store_true", help="Show read-only CPU, GPU, VRAM, RAM and firmware capability inventory.")
    parser.add_argument(
        "--profile", choices=PROFILES, default="balanced",
        help="Profile for --apply/--dry-run: balanced, gaming, latency, or throughput (default: balanced).",
    )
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
            show_dry_run(args.timeout, args.profile)
            return 0
        if args.hardware:
            show_hardware_report()
            return 0
        if args.apply:
            require_root()
            require_supported_os()
            _, plan = _host_profile_plan(args.profile)
            apply_config(GRUB_FILE, BACKUP_DIR, args.timeout, kernel_args=plan["arguments"])
            print("[FLASH][OK] GRUB menu and selected hardware profile applied; update-grub completed.")
            print(f"[FLASH][INFO] Performance profile: {args.profile}")
            print("[FLASH][INFO] Added kernel arguments: " + (" ".join(plan["arguments"]) if plan["arguments"] else "(none)"))
            for note in plan["notes"]:
                print(f"[FLASH][INFO] {note}")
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
