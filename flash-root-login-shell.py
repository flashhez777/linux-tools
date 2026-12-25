#!/usr/bin/env python3
"""Login-shell adapter: elevate interactive sessions to a root login shell."""

from __future__ import annotations

import json
import os
import pwd
import shutil
import stat
import sys
from pathlib import Path
from typing import Sequence

INSTALL_ID = "FLASH_ROOT_TERMINAL_V2"
STATE_DIR = Path("/var/lib/flash-root-terminal/users")
WRAPPER_PATH = Path("/usr/local/libexec/flash-root-terminal/flash-root-login-shell")


def should_elevate(
    uid: int,
    target_uid: int,
    is_tty: bool,
    shell_args: Sequence[str],
) -> bool:
    """Elevate only the configured account's interactive terminal sessions."""
    if uid == 0 or uid != target_uid or not is_tty:
        return False
    skip_option_value = False
    value_options = {
        "-o", "-O", "--rcfile", "--init-file", "--startup-file",
        "--init-command", "--features",
    }
    for index, argument in enumerate(shell_args):
        if skip_option_value:
            skip_option_value = False
            continue
        if argument in ("-c", "--command", "-s"):
            return False
        if argument in value_options:
            skip_option_value = True
            continue
        if argument == "--":
            return index + 1 >= len(shell_args)
        if argument.startswith("-"):
            if not argument.startswith("--") and "c" in argument[1:]:
                return False
            continue
        # A non-option positional argument is a script/command file, not a
        # terminal shell session. Do not silently run it as root.
        return False
    return True


def build_original_argv(
    original_shell: str,
    shell_args: Sequence[str],
    is_login: bool,
) -> list[str]:
    """Build argv for the original shell without losing login-shell semantics."""
    arguments = list(shell_args)
    login_markers = {"-flash-root-login-shell", "-flash-root-login-shell.py"}
    if is_login and arguments and arguments[0] in login_markers:
        arguments.pop(0)
    argv0 = "-" + Path(original_shell).name if is_login else original_shell
    return [argv0, *arguments]


def add_shell_registration(lines: Sequence[str], marker: str, wrapper: str) -> list[str]:
    """Append one FLASH-owned /etc/shells marker/path pair, without duplicates."""
    result = list(lines)
    if marker in result:
        index = result.index(marker)
        if index + 1 >= len(result) or result[index + 1] != wrapper:
            raise RuntimeError("FLASH /etc/shells marker exists but its wrapper entry differs.")
        return result
    if wrapper in result:
        return result
    result.extend((marker, wrapper))
    return result


def remove_shell_registration(lines: Sequence[str], marker: str, wrapper: str) -> list[str]:
    """Remove only the exact adjacent marker/path pair owned by this installation."""
    result = list(lines)
    if marker not in result:
        return result
    index = result.index(marker)
    if index + 1 >= len(result) or result[index + 1] != wrapper:
        raise RuntimeError("FLASH /etc/shells entry was edited; refusing to remove it.")
    del result[index:index + 2]
    return result


def remove_all_shell_registrations(lines: Sequence[str], wrapper: str) -> list[str]:
    """Remove only FLASH-owned marker/path pairs for this shared wrapper."""
    result: list[str] = []
    index = 0
    source = list(lines)
    while index < len(source):
        line = source[index]
        if line.startswith("# FLASH_ROOT_TERMINAL_SHELL_UID_"):
            if index + 1 >= len(source) or source[index + 1] != wrapper:
                raise RuntimeError("A FLASH /etc/shells marker was edited; refusing to remove it.")
            index += 2
            continue
        result.append(line)
        index += 1
    return result


def _load_state(uid: int) -> dict | None:
    path = STATE_DIR / f"{uid}.json"
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise RuntimeError(f"Unsafe FLASH root-terminal state path: {path}")
    if info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022 or not (stat.S_IMODE(info.st_mode) & 0o004):
        raise RuntimeError(f"FLASH root-terminal state is not protected by root ownership: {path}")
    state = json.loads(path.read_text(encoding="utf-8"))
    if (
        state.get("install_id") != INSTALL_ID
        or state.get("version") != 2
        or int(state.get("uid", -1)) != uid
        or state.get("wrapper_path") != str(WRAPPER_PATH)
    ):
        raise RuntimeError(f"FLASH root-terminal state identity mismatch: {path}")
    return state


def main() -> int:
    uid = os.getuid()
    try:
        account = pwd.getpwuid(uid)
        state = _load_state(uid)
        if state is None:
            if account.pw_shell == str(WRAPPER_PATH):
                print(
                    "[FLASH][ERROR] Root-terminal state is missing; refusing a shell loop.",
                    file=sys.stderr,
                )
                return 126
            original_shell = account.pw_shell or "/bin/sh"
            target_uid = -1
        else:
            original_shell = str(state["original_shell"])
            target_uid = uid

        shell_path = Path(original_shell)
        if not shell_path.is_absolute() or not shell_path.is_file() or not os.access(shell_path, os.X_OK):
            print(f"[FLASH][ERROR] Original login shell is unavailable: {original_shell}", file=sys.stderr)
            return 126

        args = list(sys.argv[1:])
        login_markers = {
            "-" + Path(__file__).name,
            "-" + Path(__file__).stem,
            "-flash-root-login-shell",
        }
        is_login = bool(args and args[0] in login_markers)
        if is_login:
            args.pop(0)

        is_tty = sys.stdin.isatty() and sys.stdout.isatty() and sys.stderr.isatty()
        if should_elevate(uid, target_uid, is_tty, args):
            sudo = shutil.which("sudo")
            if not sudo:
                print("[FLASH][ERROR] sudo is unavailable; cannot start a root terminal.", file=sys.stderr)
                return 126
            os.execv(sudo, [sudo, "-i"])

        os.execv(original_shell, build_original_argv(original_shell, args, is_login))
        return 0
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 126


if __name__ == "__main__":
    raise SystemExit(main())
