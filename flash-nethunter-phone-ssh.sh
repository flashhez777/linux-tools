#!/data/data/com.termux/files/usr/bin/bash
# FLASH NetHunter Termux Bridge — install an ADB-only, key-authenticated SSH endpoint.
set -Eeuo pipefail

PORT="${NH_REMOTE_PORT:-8022}"
PUBKEY_FILE="${1:-$HOME/storage/downloads/flash-nethunter-bridge.pub}"
USER_FILE="$HOME/storage/downloads/flash-nethunter-bridge.user"
SSH_DIR="$HOME/.ssh"
CONFIG="$HOME/.ssh/flash-nethunter-sshd_config"
PIDFILE="$PREFIX/var/run/flash-nethunter-bridge-sshd.pid"
LOGFILE="$PREFIX/var/log/flash-nethunter-bridge-sshd.log"
HOSTKEY="$PREFIX/etc/ssh/ssh_host_ed25519_key"
TERMUX_USER="$(id -un)"

info() { printf '[FLASH NetHunter][MOBILE] %s\n' "$*"; }
fail() { printf '[FLASH NetHunter][MOBILE][ERROR] %s\n' "$*" >&2; exit 1; }

[[ -n "${PREFIX:-}" && -x "$PREFIX/bin/pkg" ]] || fail "Run this inside the Termux app, not inside the Kali nh shell."
[[ "$PORT" =~ ^[0-9]+$ ]] && (( 10#$PORT >= 1024 && 10#$PORT <= 65535 )) || fail "NH_REMOTE_PORT must be between 1024 and 65535."
[[ "$TERMUX_USER" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || fail "Unexpected Termux account name: $TERMUX_USER"

# Android grants shared-storage access through a phone-side permission prompt.
termux-setup-storage >/dev/null 2>&1 || true
[[ -d "$HOME/storage/downloads" ]] || fail "Grant Termux storage access when Android prompts, then run this command again."
[[ -r "$PUBKEY_FILE" ]] || fail "PC public key not found at $PUBKEY_FILE. Run the PC installer first, then retry."

read -r KEY_TYPE KEY_DATA KEY_COMMENT < "$PUBKEY_FILE" || true
[[ "$KEY_TYPE" == "ssh-ed25519" && "$KEY_DATA" =~ ^[A-Za-z0-9+/=]+$ ]] || fail "The supplied public key is not a valid single-line Ed25519 key."

if ! command -v sshd >/dev/null 2>&1 || ! command -v ssh-keygen >/dev/null 2>&1; then
  info "Installing Termux OpenSSH..."
  pkg update -y
  pkg install -y openssh
fi

install -d -m 0700 "$SSH_DIR"
install -d -m 0700 "$PREFIX/etc/ssh"
install -d -m 0700 "$PREFIX/var/run" "$PREFIX/var/log"
printf '%s %s %s\n' "$KEY_TYPE" "$KEY_DATA" "${KEY_COMMENT:-FLASH-NetHunter-PC}" > "$SSH_DIR/authorized_keys"
chmod 0600 "$SSH_DIR/authorized_keys"

if [[ ! -s "$HOSTKEY" ]]; then
  ssh-keygen -q -t ed25519 -N '' -f "$HOSTKEY" -C "FLASH-NetHunter-Termux-Host"
fi
chmod 0600 "$HOSTKEY"

# Stop only the bridge daemon recorded by this helper.
if [[ -s "$PIDFILE" ]]; then
  OLD_PID="$(cat "$PIDFILE" 2>/dev/null || true)"
  if [[ "$OLD_PID" =~ ^[0-9]+$ ]] && kill -0 "$OLD_PID" 2>/dev/null; then
    kill "$OLD_PID" 2>/dev/null || true
    for _ in {1..20}; do
      kill -0 "$OLD_PID" 2>/dev/null || break
      sleep 0.1
    done
  fi
  rm -f "$PIDFILE"
fi

cat > "$CONFIG" <<CONFIG_EOF
Port $PORT
AddressFamily inet
ListenAddress 127.0.0.1
HostKey $HOSTKEY
PidFile $PIDFILE
AuthorizedKeysFile .ssh/authorized_keys
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
PermitRootLogin no
AllowUsers $TERMUX_USER
AllowAgentForwarding no
AllowTcpForwarding no
X11Forwarding no
PermitTunnel no
PrintMotd no
UseDNS no
CONFIG_EOF
chmod 0600 "$CONFIG"

sshd -t -f "$CONFIG" || fail "OpenSSH rejected the generated configuration. See $CONFIG"
sshd -f "$CONFIG" -E "$LOGFILE"
sleep 0.4
[[ -s "$PIDFILE" ]] || {
  [[ -f "$LOGFILE" ]] && tail -n 40 "$LOGFILE" >&2
  fail "Termux sshd did not start. Review $LOGFILE"
}
kill -0 "$(cat "$PIDFILE")" 2>/dev/null || {
  [[ -f "$LOGFILE" ]] && tail -n 40 "$LOGFILE" >&2
  fail "Termux sshd exited immediately. Review $LOGFILE"
}

printf '%s\n' "$TERMUX_USER" > "$USER_FILE"
chmod 0600 "$USER_FILE"
info "Key authentication configured for Termux user '$TERMUX_USER'."
info "SSH listens only on 127.0.0.1:$PORT; password authentication is disabled."
info "Return to the PC and run: ~/.local/bin/nethunter-connect"
