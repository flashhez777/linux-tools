#!/usr/bin/env bash
# FLASH NetHunter Phone SSH — start an SSH server inside the Kali NetHunter root shell.
set -Eeuo pipefail

PORT="${NH_REMOTE_PORT:-2222}"
SSH_USER="${NH_SSH_USER:-kali}"
CONF="/run/flash-nethunter-sshd.conf"
PIDFILE="/run/flash-nethunter-sshd.pid"

info() { printf '[FLASH NetHunter][PHONE] %s\n' "$*"; }
fail() { printf '[FLASH NetHunter][PHONE][ERROR] %s\n' "$*" >&2; exit 1; }

[[ "$PORT" =~ ^[0-9]+$ ]] && (( 10#$PORT >= 1024 && 10#$PORT <= 65535 )) || fail "NH_REMOTE_PORT must be between 1024 and 65535."
[[ "$SSH_USER" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || fail "Invalid SSH username: $SSH_USER"
[[ "$(id -u)" -eq 0 ]] || fail "Run inside the NetHunter Kali root shell: nh -r"
command -v apt-get >/dev/null 2>&1 || fail "This must run inside Kali NetHunter, not the Android/Termux shell."

if ! command -v /usr/sbin/sshd >/dev/null 2>&1; then
  info "Installing OpenSSH server..."
  export DEBIAN_FRONTEND=noninteractive
  apt-get -o DPkg::Lock::Timeout=180 update
  apt-get -o DPkg::Lock::Timeout=180 install -y openssh-server
fi

id "$SSH_USER" >/dev/null 2>&1 || fail "NetHunter user '$SSH_USER' does not exist. Set NH_SSH_USER to an existing account."

# Ensure the account can start an interactive shell.
USER_SHELL="$(getent passwd "$SSH_USER" | cut -d: -f7)"
case "$USER_SHELL" in
  */nologin|*/false|'')
    if command -v usermod >/dev/null 2>&1; then
      usermod -s /bin/bash "$SSH_USER"
    else
      fail "User '$SSH_USER' has no interactive shell and usermod is unavailable."
    fi
    ;;
esac

# Ask for a password only when the account currently has no usable password.
PASS_STATUS="$(passwd -S "$SSH_USER" 2>/dev/null | awk '{print $2}' || true)"
if [[ "$PASS_STATUS" == "L" || "$PASS_STATUS" == "NP" || -z "$PASS_STATUS" ]]; then
  info "The '$SSH_USER' account needs an SSH password. Set one now."
  passwd "$SSH_USER"
fi

install -d -m 0755 /run/sshd /var/run/sshd /etc/ssh
ssh-keygen -A

# Stop only the SSH daemon instance owned by this bridge.
if [[ -s "$PIDFILE" ]]; then
  old_pid="$(cat "$PIDFILE" 2>/dev/null || true)"
  if [[ "$old_pid" =~ ^[0-9]+$ ]] && kill -0 "$old_pid" 2>/dev/null; then
    kill "$old_pid" 2>/dev/null || true
    for _ in {1..30}; do
      kill -0 "$old_pid" 2>/dev/null || break
      sleep 0.1
    done
  fi
  rm -f "$PIDFILE"
fi

cat > "$CONF" <<CONFIG
Port $PORT
AddressFamily inet
ListenAddress 127.0.0.1
HostKey /etc/ssh/ssh_host_ed25519_key
HostKey /etc/ssh/ssh_host_rsa_key
PidFile $PIDFILE
PasswordAuthentication yes
KbdInteractiveAuthentication no
PubkeyAuthentication yes
PermitRootLogin no
AllowUsers $SSH_USER
UsePAM no
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PrintMotd no
Subsystem sftp internal-sftp
CONFIG
chmod 0600 "$CONF"

/usr/sbin/sshd -t -f "$CONF" || fail "OpenSSH configuration validation failed."
/usr/sbin/sshd -f "$CONF"
sleep 0.3

if [[ ! -s "$PIDFILE" ]]; then
  fail "sshd did not create its PID file. Check the NetHunter environment and /run permissions."
fi

info "SSH is listening only on 127.0.0.1:$PORT for '$SSH_USER'."
info "On the PC, run: ~/.local/bin/nethunter-connect"
info "Keep NetHunter open while connected. Stop this SSH instance with: kill \"\$(cat '$PIDFILE')\""
