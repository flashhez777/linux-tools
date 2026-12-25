#!/usr/bin/env python3
"""Manage a per-account default root login shell for all terminal emulators."""

from __future__ import annotations

import argparse
import json
import os
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence

INSTALL_ID = "FLASH_ROOT_TERMINAL_V2"
STATE_VERSION = 2
SYSTEM_ROOT = Path("/var/lib/flash-root-terminal")
STATE_DIR = SYSTEM_ROOT / "users"
WRAPPER_DIR = Path("/usr/local/libexec/flash-root-terminal")
WRAPPER_PATH = WRAPPER_DIR / "flash-root-login-shell"
CLI_PATH = WRAPPER_DIR / "flash-root-terminal.py"
LAUNCHER_PATH = Path("/usr/local/bin/flash-root-terminal")
SHELLS_PATH = Path("/etc/shells")

SHELLS_EDITOR = r"""
import os, stat, sys, tempfile
path, action, marker, wrapper = sys.argv[1:]
if os.path.islink(path):
    raise SystemExit("Refusing to edit a symbolic link: " + path)
st = os.stat(path)
if not stat.S_ISREG(st.st_mode):
    raise SystemExit("Expected a regular file: " + path)
with open(path, "r", encoding="utf-8") as handle:
    original = handle.read()
lines = original.splitlines()
if action == "add":
    if marker in lines:
        index = lines.index(marker)
        if index + 1 >= len(lines) or lines[index + 1] != wrapper:
            raise SystemExit("FLASH marker exists but its shell entry differs.")
        print("already")
        raise SystemExit(0)
    if wrapper in lines:
        print("existing")
        raise SystemExit(0)
    lines.extend((marker, wrapper))
    result = "\n".join(lines) + "\n"
elif action == "remove":
    if marker not in lines:
        print("absent")
        raise SystemExit(0)
    index = lines.index(marker)
    if index + 1 >= len(lines) or lines[index + 1] != wrapper:
        raise SystemExit("FLASH /etc/shells registration was edited; preserving it.")
    del lines[index:index + 2]
    result = "\n".join(lines) + ("\n" if original.endswith("\n") and lines else "")
elif action == "remove-all":
    kept = []
    index = 0
    while index < len(lines):
        if lines[index].startswith("# FLASH_ROOT_TERMINAL_SHELL_UID_"):
            if index + 1 >= len(lines) or lines[index + 1] != wrapper:
                raise SystemExit("A FLASH /etc/shells marker was edited; preserving it.")
            index += 2
            continue
        kept.append(lines[index])
        index += 1
    lines = kept
    result = "\n".join(lines) + ("\n" if original.endswith("\n") and lines else "")
else:
    raise SystemExit("Invalid /etc/shells operation.")
fd, temporary = tempfile.mkstemp(prefix=".flash-root-terminal-", dir=os.path.dirname(path))
try:
    os.fchown(fd, st.st_uid, st.st_gid)
    os.fchmod(fd, stat.S_IMODE(st.st_mode))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(result)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
finally:
    try:
        os.unlink(temporary)
    except FileNotFoundError:
        pass
print("added" if action == "add" else "removed")
"""


def _target_account(explicit_uid: int | None = None) -> pwd.struct_passwd:
    if explicit_uid is not None:
        uid = explicit_uid
        if os.geteuid() != 0 and uid != os.geteuid():
            raise RuntimeError("A normal user may manage only their own login shell.")
    elif os.geteuid() == 0:
        raw_uid = os.environ.get("SUDO_UID")
        if not raw_uid or not raw_uid.isdigit():
            raise RuntimeError("Run as the target user or through sudo so SUDO_UID identifies the account.")
        uid = int(raw_uid)
    else:
        uid = os.geteuid()

    if uid == 0:
        raise RuntimeError("The root account is not a supported target; configure a normal user account.")
    try:
        return pwd.getpwuid(uid)
    except KeyError as exc:
        raise RuntimeError(f"No passwd entry exists for UID {uid}.") from exc


def _state_path(uid: int) -> Path:
    return STATE_DIR / f"{uid}.json"


def _marker(uid: int) -> str:
    return f"# FLASH_ROOT_TERMINAL_SHELL_UID_{uid}"


def _run_privileged(
    command: Sequence[str],
    *,
    input_text: str | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    argv = list(command)
    if os.geteuid() != 0:
        sudo = shutil.which("sudo")
        if not sudo:
            raise RuntimeError("sudo is required to change the account login shell.")
        argv.insert(0, sudo)
    result = subprocess.run(argv, input=input_text, text=True, capture_output=True, check=False)
    if check and result.returncode:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit status {result.returncode}"
        raise RuntimeError(f"Command failed ({' '.join(command)}): {detail}")
    return result


def _read_root_state(uid: int) -> dict | None:
    path = _state_path(uid)
    result = _run_privileged(["cat", str(path)], check=False)
    if result.returncode:
        return None
    state = json.loads(result.stdout)
    if (
        state.get("install_id") != INSTALL_ID
        or state.get("version") != STATE_VERSION
        or int(state.get("uid", -1)) != uid
        or state.get("username") is None
        or state.get("wrapper_path") != str(WRAPPER_PATH)
    ):
        raise RuntimeError(f"Unrecognized or mismatched FLASH root-terminal state: {path}")
    return state


def _write_root_state(state: dict) -> None:
    uid = int(state["uid"])
    _run_privileged(["install", "-d", "-o", "root", "-g", "root", "-m", "0755", str(STATE_DIR)])
    fd, temporary_name = tempfile.mkstemp(prefix="flash-root-terminal-state-")
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        _run_privileged([
            "install", "-o", "root", "-g", "root", "-m", "0600",
            str(temporary), str(_state_path(uid)),
        ])
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _edit_shells(action: str, uid: int) -> str:
    result = _run_privileged([
        "python3", "-c", SHELLS_EDITOR, str(SHELLS_PATH),
        action, _marker(uid), str(WRAPPER_PATH),
    ])
    return result.stdout.strip()


def _getent_accounts_using_wrapper(exclude_uid: int) -> list[int]:
    result = _run_privileged(["getent", "passwd"], check=True)
    users: list[int] = []
    for line in result.stdout.splitlines():
        fields = line.split(":")
        if len(fields) >= 7 and fields[6] == str(WRAPPER_PATH):
            try:
                uid = int(fields[2])
            except ValueError:
                continue
            if uid != exclude_uid:
                users.append(uid)
    return users


def _sudo_authenticate() -> None:
    if os.geteuid() != 0:
        sudo = shutil.which("sudo")
        if not sudo:
            raise RuntimeError("sudo is required to enable root terminal sessions.")
        result = subprocess.run([sudo, "-v"], text=True, capture_output=True, check=False)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "sudo authentication was not granted.")


def _legacy_state_path(account: pwd.struct_passwd) -> Path:
    xdg_state = os.environ.get("XDG_STATE_HOME")
    if xdg_state and Path(xdg_state).is_absolute():
        return Path(xdg_state) / "flash-root-terminal" / "state.json"
    return Path(account.pw_dir) / ".local" / "state" / "flash-root-terminal" / "state.json"


def _restore_legacy_xfce_state(path_value: str | None, uid: int) -> None:
    if not path_value:
        return
    state_path = Path(path_value)
    if state_path.is_symlink() or not state_path.exists():
        return
    state_info = state_path.stat()
    if state_info.st_uid != uid or not stat.S_ISREG(state_info.st_mode):
        raise RuntimeError(f"Legacy XFCE state is not owned by the target user; preserving: {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if state.get("install_id") != "FLASH_ROOT_TERMINAL_V1" or state.get("version") != 1:
        raise RuntimeError(f"Unrecognized legacy XFCE state; preserving: {state_path}")

    config = Path(str(state.get("config_path", "")))
    if not config.is_absolute() or config.is_symlink():
        raise RuntimeError("Legacy XFCE configuration path is invalid or a symbolic link; preserving it.")
    if not config.exists():
        state_path.unlink()
        return
    config_info = config.stat()
    if config_info.st_uid != uid or not stat.S_ISREG(config_info.st_mode):
        raise RuntimeError(f"Legacy XFCE configuration is not owned by the target user; preserving: {config}")

    lines = config.read_text(encoding="utf-8").splitlines()
    for key, value in state["managed_values"].items():
        values = [line.split("=", 1)[1].strip() for line in lines if line.lstrip().startswith(key + "=")]
        if values != [value]:
            raise RuntimeError(
                f"Legacy XFCE setting {key} was edited; preserving it and the backup at {state_path}."
            )

    restored = [
        line for line in lines
        if not any(line.lstrip().startswith(key + "=") for key in state["managed_values"])
    ]
    insertions: list[tuple[int, str]] = []
    for entries in state["original_entries"].values():
        insertions.extend((int(entry["index"]), str(entry["line"])) for entry in entries)
    for index, line in sorted(insertions, key=lambda item: item[0]):
        restored.insert(min(index, len(restored)), line)

    if not state.get("config_existed") and not restored:
        config.unlink()
    else:
        content = "\n".join(restored)
        if restored and state.get("trailing_newline", True):
            content += "\n"
        fd, temporary_name = tempfile.mkstemp(prefix=".flash-root-terminal-restore-", dir=config.parent)
        temporary = Path(temporary_name)
        try:
            os.fchown(fd, uid, config_info.st_gid)
            os.fchmod(fd, int(state.get("config_mode", stat.S_IMODE(config_info.st_mode))))
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, config)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
    state_path.unlink()


def _migrate_legacy_command(account: pwd.struct_passwd) -> None:
    """Replace only the V1 user-local CLI with a shim to the system manager."""
    legacy = Path(account.pw_dir) / ".local" / "bin" / "flash-root-terminal"
    if legacy.parent.is_symlink() or legacy.is_symlink() or not legacy.exists():
        return
    info = legacy.stat()
    if info.st_uid != account.pw_uid or not stat.S_ISREG(info.st_mode):
        print(f"[FLASH][WARN] Preserving non-user-owned legacy command: {legacy}")
        return
    try:
        source = legacy.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print(f"[FLASH][WARN] Could not inspect legacy command; preserving it: {legacy}")
        return
    if 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"' not in source:
        return

    shim = (
        "#!/usr/bin/env bash\\n"
        "# FLASH_ROOT_TERMINAL_COMMAND_V2\\n"
        'exec /usr/local/bin/flash-root-terminal "$@"\\n'
    )
    fd, temporary_name = tempfile.mkstemp(prefix=".flash-root-terminal-v2-", dir=legacy.parent)
    temporary = Path(temporary_name)
    try:
        os.fchown(fd, account.pw_uid, info.st_gid)
        os.fchmod(fd, stat.S_IMODE(info.st_mode) | 0o100)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\\n") as handle:
            handle.write(shim)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, legacy)
        print(f"[FLASH][INFO] Updated the previous user-local command to forward to {LAUNCHER_PATH}.")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def install(uid: int | None = None) -> int:
    account = _target_account(uid)
    state_path = _state_path(account.pw_uid)
    existing = _read_root_state(account.pw_uid)
    if existing is not None:
        if account.pw_shell != str(WRAPPER_PATH):
            raise RuntimeError("FLASH state exists but the account shell changed; refusing to overwrite the user's change.")
        print(f"Root terminal default is already active for {account.pw_name}.")
        return 0
    if account.pw_shell == str(WRAPPER_PATH):
        raise RuntimeError("The account already uses the FLASH shell wrapper but its state file is missing.")

    original_shell = account.pw_shell or "/bin/sh"
    original_shell_path = Path(original_shell)
    if not original_shell_path.is_absolute() or not original_shell_path.is_file() or not os.access(original_shell_path, os.X_OK):
        raise RuntimeError(f"Original login shell is not an executable absolute path: {original_shell}")

    wrapper_source = Path(__file__).with_name("flash-root-login-shell.py")
    if not wrapper_source.is_file():
        raise RuntimeError(f"Companion login-shell wrapper is missing: {wrapper_source}")
    marker = _marker(account.pw_uid)

    _sudo_authenticate()
    _run_privileged(["install", "-D", "-o", "root", "-g", "root", "-m", "0755", str(wrapper_source), str(WRAPPER_PATH)])
    entry_result = _edit_shells("add", account.pw_uid)
    state = {
        "install_id": INSTALL_ID,
        "version": STATE_VERSION,
        "uid": account.pw_uid,
        "username": account.pw_name,
        "original_shell": original_shell,
        "wrapper_path": str(WRAPPER_PATH),
        "shells_entry_added": entry_result == "added",
        "legacy_state_path": str(_legacy_state_path(account)),
    }
    try:
        _write_root_state(state)
        _run_privileged(["chsh", "-s", str(WRAPPER_PATH), account.pw_name])
    except Exception:
        _run_privileged(["chsh", "-s", original_shell, account.pw_name], check=False)
        if entry_result == "added":
            _edit_shells("remove", account.pw_uid)
        _run_privileged(["rm", "-f", "--", str(state_path)], check=False)
        if not _getent_accounts_using_wrapper(account.pw_uid):
            _run_privileged(["rm", "-f", "--", str(WRAPPER_PATH)], check=False)
        raise

    _migrate_legacy_command(account)
    print(f"Default login shell changed for {account.pw_name}: {WRAPPER_PATH}")
    print("New interactive terminal sessions now start through sudo -i, across terminal emulators using the account's default shell.")
    print("Non-interactive shell commands continue through the original shell.")
    print("Interactive SSH/TTY logins for this account also elevate; use 'flash-root-terminal user-shell' for a normal-user shell.")
    print("Close and reopen terminal sessions to apply the new default.")
    return 0


def status(uid: int | None = None) -> int:
    account = _target_account(uid)
    state = _read_root_state(account.pw_uid)
    if state is None:
        print(f"Root terminal default: not installed for {account.pw_name}.")
        print(f"Current login shell: {account.pw_shell}")
        return 0
    active = account.pw_shell == str(WRAPPER_PATH)
    print(f"Root terminal default: {'active' if active else 'modified (not active)'} for {account.pw_name}.")
    print(f"Current login shell: {account.pw_shell}")
    print(f"Original login shell: {state['original_shell']}")
    print(f"Shared terminal wrapper: {WRAPPER_PATH}")
    return 0


def uninstall(uid: int | None = None) -> int:
    account = _target_account(uid)
    state = _read_root_state(account.pw_uid)
    if state is None:
        _restore_legacy_xfce_state(str(_legacy_state_path(account)), account.pw_uid)
        print(f"No universal root-terminal default is installed for {account.pw_name}.")
        return 0

    if account.pw_shell == str(WRAPPER_PATH):
        _restore_legacy_xfce_state(state.get("legacy_state_path"), account.pw_uid)
        _run_privileged(["chsh", "-s", str(state["original_shell"]), account.pw_name])
    elif account.pw_shell == str(state["original_shell"]):
        _restore_legacy_xfce_state(state.get("legacy_state_path"), account.pw_uid)
    else:
        raise RuntimeError(
            f"The account login shell was changed manually to {account.pw_shell}; refusing to overwrite it."
        )

    _run_privileged(["rm", "-f", "--", str(_state_path(account.pw_uid))])
    other_users = _getent_accounts_using_wrapper(account.pw_uid)
    if not other_users:
        _edit_shells("remove-all", account.pw_uid)
        _run_privileged(["rm", "-f", "--", str(WRAPPER_PATH)])
    print(f"Restored {account.pw_name}'s original login shell: {state['original_shell']}")
    print("New terminal sessions will use the original shell again.")
    return 0


def user_shell(uid: int | None = None) -> int:
    account = _target_account(uid)
    state = _read_root_state(account.pw_uid)
    original_shell = str(state["original_shell"]) if state else account.pw_shell
    shell = Path(original_shell)
    if not shell.is_absolute() or not shell.is_file() or not os.access(shell, os.X_OK):
        raise RuntimeError(f"Original login shell is unavailable: {original_shell}")
    if os.geteuid() == 0:
        runuser = shutil.which("runuser")
        if not runuser:
            raise RuntimeError("runuser is required to open a normal-user shell from the root terminal.")
        os.execv(runuser, [runuser, "-u", account.pw_name, "--", original_shell, "-l"])
    os.execv(original_shell, ["-" + shell.name])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Make the account's default interactive login shell a root terminal across terminal emulators."
    )
    sub = parser.add_subparsers(dest="action", required=True)
    actions = {}
    for name, function, help_text in (
        ("install", install, "set the account's default shell to the root-terminal adapter"),
        ("status", status, "inspect the account's default root-terminal shell"),
        ("uninstall", uninstall, "restore the original account shell"),
        ("user-shell", user_shell, "open a normal-user shell inside the current terminal"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("--uid", type=int, default=None, help=argparse.SUPPRESS)
        actions[name] = function
    args = parser.parse_args(argv)
    try:
        return actions[args.action](args.uid)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
