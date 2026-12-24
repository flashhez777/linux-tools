#!/usr/bin/env bash
set -Eeuo pipefail
[[ "$EUID" -eq 0 ]] || { echo "Run: curl ... | sudo bash" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }
TMP=""
cleanup() { [[ -z "$TMP" ]] || rm -rf -- "$TMP"; }
trap cleanup EXIT
SOURCE=""
SCRIPT_DIR="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")" 2>/dev/null && pwd -P || true)"
if [[ -n "$SCRIPT_DIR" && -f "$SCRIPT_DIR/flash_cpu_engine.py" ]]; then
  SOURCE="$SCRIPT_DIR/flash_cpu_engine.py"
else
  command -v curl >/dev/null 2>&1 || { echo "curl is required for streamed installation" >&2; exit 1; }
  TMP="$(mktemp -d)"
  SOURCE="$TMP/flash_cpu_engine.py"
  URL="\${FLASH_CPU_ENGINE_SOURCE_URL:-https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cpu-engine/flash_cpu_engine.py}"
  curl -fL --retry 3 --connect-timeout 15 "$URL" -o "$SOURCE"
fi
python3 -m py_compile "$SOURCE"
install -d -m 0755 /usr/lib/flash-cpu-engine /usr/local/sbin /var/lib/flash-cpu-engine
install -m 0755 "$SOURCE" /usr/lib/flash-cpu-engine/flash_cpu_engine.py
ln -sfn /usr/lib/flash-cpu-engine/flash_cpu_engine.py /usr/local/sbin/flash-cpu-engine
/usr/local/sbin/flash-cpu-engine detect >/var/lib/flash-cpu-engine/last-detection.json
cat <<'EOF'
FLASH CPU Engine installed.
  flash-cpu-engine detect
  flash-cpu-engine turbo status
  sudo flash-cpu-engine turbo enable|disable
  sudo flash-cpu-engine profile performance|gaming|creator|balanced|efficiency|throughput|latency
  sudo flash-cpu-engine smt on|off
  flash-cpu-engine placement performance
  sudo flash-cpu-engine task-profile PID gaming
  sudo flash-cpu-engine task-restore
  sudo flash-cpu-engine restore
Uses documented Linux kernel interfaces; no custom kernel module or raw register writes.
EOF
