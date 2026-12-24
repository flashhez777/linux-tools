#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")" && pwd -P)"
[[ "$EUID" -eq 0 ]] || { echo "Run: sudo bash $0" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }
install -d -m 0755 /usr/lib/flash-cpu-engine /usr/local/sbin /var/lib/flash-cpu-engine
install -m 0755 "$ROOT/flash_cpu_engine.py" /usr/lib/flash-cpu-engine/flash_cpu_engine.py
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
Uses supported Linux kernel interfaces; no custom kernel module or raw register writes.
EOF
