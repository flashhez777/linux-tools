# FLASH Elliot Security & Developer Workstation 3.0

FLASH Elliot Desktop Widgets 3.0 extends the earlier six-panel Conky HUD into an eight-panel local security and developer observability workstation. It adds packet-metadata capture, a shared telemetry sampler, kernel pressure/tracing visibility, service diagnostics, developer-tool inventory, and a compact desktop AI chat window. Kali Linux with Xfce/X11 is the primary target.

## Eight live panels

| Panel | Information |
|---|---|
| System core | Host, uptime, CPU load/per-core utilization, RAM, swap, temperature and GPU counters where exported |
| Network operations | Interface, local IPv4, RX/TX, TCP/UDP states, local listeners, process/PID-to-socket ownership where exposed, packet rate, protocol distribution, recent header events, top peers and flow estimates |
| Process intel | Top CPU and memory consumers from readable procfs entries |
| Hardware watch | CPU/GPU identity, PCI drivers, sensors, power data, kernel PSI and tracing tool availability |
| Security events | Failed services, local firewall/security-service state and recent kernel errors |
| Developer workbench | Compilers, runtimes, debuggers, tracing utilities and local Docker/Podman inventory |
| Storage / I/O | Block read/write rates, mounted filesystem capacity and Linux I/O pressure |
| Market telemetry | Cached BTC/ETH/SOL reference quotes |

Each Conky panel remains user-editable under ~/.config/flash-elliot-widgets/panels/. The central desktop area is intentionally kept relatively clear.

## Packet capture: real but deliberately bounded

The capture worker uses TShark and the small dumpcap helper. It captures the local default-route interface (or the local any pseudo-interface when route detection fails), disables promiscuous mode (-p), and limits the snap length to 128 bytes. TShark emits only an explicit field allow-list: timestamp, frame length, protocol stack, source/destination IP addresses, TCP/UDP ports, TCP flags and a DNS query/response indicator.

FLASH does not write PCAP files or render/persist packet payloads. TShark necessarily receives a transient packet buffer of at most 128 bytes for protocol dissection; the selected output fields do not include application data. DNS names, URLs, credentials and decrypted session contents are not stored. The worker does not scan remote hosts, enumerate other devices, modify routes or change firewall rules. It is local machine metadata, not network-wide monitoring or an IDS.

The worker aggregates at most 5,000 recent events in memory. A bounded JSONL metadata log is stored at ~/.cache/flash-elliot-widgets/packet-metadata.jsonl with owner-only permissions and size-limited rotation. Endpoint IPs, ports, protocols, timing and peer relationships can still be sensitive. FLASH does not upload this local log. Use uninstall --purge to remove it.

Only dumpcap receives capture privileges through the system wireshark group. TShark, the packet analyzer, chat UI and telemetry collector run as the logged-in user. If dumpcap permissions fail, capture remains inactive; FLASH does not run the whole dashboard as root.

## Performance architecture

Previously, separate Conky panels each launched overlapping procfs, sysfs, socket, hardware and tool-version probes. Version 3 starts one user-level telemetry sampler and gives each panel a cached text snapshot.

| Section | Sampling target |
|---|---:|
| CPU, memory, system, per-core, network | 3 seconds |
| Packet metadata | 2 seconds |
| Connections and processes | 6 seconds |
| Storage | 8 seconds |
| Hardware | 12 seconds |
| Kernel counters/PSI | 6 seconds |
| Security events | 20 seconds |
| Developer-tool inventory | 120 seconds |
| Market quotes | 300 seconds |

The sampler uses a four-worker bounded thread pool and independently schedules sections. Slow developer-tool inventory, system journal queries and external market requests therefore do not block CPU/network sampling. This avoids repeating expensive tool-version discovery, hardware probes, system journal queries and external market requests on every panel refresh. The cache service has systemd user-service CPU and memory limits. The packet collector is separately limited to 128 MiB memory and 10% CPU quota. These are polling targets, not real-time guarantees; host load, driver latency, filesystem activity and compositor scheduling affect actual refresh times.

## AI Mini Chat: ChatGPT, Gemini and DeepSeek

The installer provides a compact desktop chat window. It starts minimized at login and can be toggled with Ctrl+Alt+Space on Xfce when that shortcut is free. Run ~/.local/bin/flash-elliot-mini-chat to open it.

### ChatGPT account sign-in

ChatGPT uses OpenAI's official Sign in with ChatGPT local-app SDK, browser OAuth and a loopback callback. Credentials are encrypted at rest using AES-256-GCM with the encryption key held in Linux Secret Service. The app can discover models from the connected account.

Signing in and permission to use an eligible ChatGPT plan are separate permissions. The user must explicitly grant optional plan usage. Not every account or workspace is eligible. This integration does not provide the user's ChatGPT conversation history. The upstream OpenAI DevKit is licensed for noncommercial use only; review that license before business/commercial use or redistribution.

Official references: https://learn.chatgpt.com/docs/sign-in-with-chatgpt, https://developers.openai.com/siwc/quickstart, https://github.com/openai/sign-in-with-chatgpt-devkit.

### Gemini account sign-in

Google login uses Google Cloud CLI Application Default Credentials through the browser. Vertex AI requests require a Google Cloud project, Vertex AI enabled and billing. An optional Gemini API key from Google AI Studio is also supported and stored in Linux Secret Service. Default model: gemini-3.8-flash.

Official references: https://developers.google.com/identity/protocols/oauth2/native-app, https://docs.cloud.google.com/gemini/platform/models/model-versions.

### DeepSeek account sign-in

The settings window opens the DeepSeek account login page and the API-key console. Sign in to your DeepSeek account, create an API key, then save it in FLASH settings. The key is stored in Linux Secret Service and sent as a Bearer token to the official API. Default model: deepseek-flash (DeepSeek V4.1 Flash).

DeepSeek documents API-key authentication; this implementation does not invent an unsupported third-party OAuth flow or scrape browser cookies/passwords.

Official references: https://api-docs.deepseek.com/, https://api-docs.deepseek.com/quick_start/pricing/.

### Local data and provider boundaries

Provider settings are stored at ~/.config/flash-elliot-widgets/mini-chat.json with mode 0600. API keys are not written to this JSON file. DeepSeek and Gemini API keys are stored in Linux Secret Service. ChatGPT's SDK credentials are encrypted with an AES-256-GCM key held there.

Conversation history stays in the mini-chat process memory and is cleared by closing the app or using New Chat. It is not persisted to disk by this component. The optional Attach system snapshot control sends a local read-only telemetry summary to the selected model only when enabled by the user.

This is a provider/API client, not a proxy for an already-signed-in browser. It does not share chatgpt.com cookies, browser history, ChatGPT conversations, subscription entitlements or browser account sessions. Provider usage and billing follow the connected provider's terms.

## Install / upgrade

Run in a logged-in Kali desktop session as the normal user. Do not use sudo for the installer.

### APT dependency handling

Version 3.0.2 includes the APT dependency isolation and fixes strict-mode local-variable initialization in the optional ChatGPT SDK setup. Version 3.0.1 separated required dashboard packages from optional integrations. Conky and Python are required; Tkinter, Secret Service/keyring tools and TShark packet capture are attempted independently. A resolver conflict for optional packages (for example a Kali rolling Wireshark transition) is reported but does not abort installation of the eight panels.

The installer deliberately does **not** request the Kali `npm` package alongside NodeSource's `nodejs` package: those packages declare a conflict. It uses an already-available compatible `npm` for the pinned ChatGPT SDK build; when it is absent, that optional SDK build is skipped rather than replacing or downgrading the user's Node.js. Likewise, TShark/dumpcap is optional: if its dependencies cannot be resolved, network telemetry and the other panels still run without packet capture.

The installer does not run a full distribution upgrade, remove packages, change APT sources, or force package downgrades to repair an unrelated mixed-repository state. If required Conky/Python packages themselves cannot be installed, it stops with an explicit error.

\`\`\`bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
\`\`\`

The installer fetches assets over HTTPS and verifies SHA-256 pins, installs required APT packages when needed, configures the wireshark capture group, installs eight panel layouts, writes per-user systemd units for the shared telemetry and packet services, and sets desktop autostart.

ChatGPT sign-in requires Node.js 22+ and an unlocked Linux Secret Service keyring. If Node is older, the installer reports that ChatGPT OAuth cannot be built. Gemini OAuth requires Google Cloud CLI, project ID, Vertex AI enabled and billing. DeepSeek browser account login is followed by API-key creation.

## Manage

\`\`\`bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-desktop-widgets start
~/.local/bin/flash-elliot-mini-chat
~/.local/bin/flash-elliot-mini-chat --toggle
~/.local/bin/flash-elliot-mini-chat --stop
\`\`\`

Service diagnostics:

\`\`\`bash
systemctl --user status flash-elliot-widget-cache.service
systemctl --user status flash-elliot-packet-monitor.service
journalctl --user -u flash-elliot-packet-monitor.service -n 80 --no-pager
\`\`\`

Config and state locations:
- Panel configs: ~/.config/flash-elliot-widgets/panels/
- Market settings: ~/.config/flash-elliot-widgets/config.json
- AI provider settings: ~/.config/flash-elliot-widgets/mini-chat.json
- Packet state: ~/.cache/flash-elliot-widgets/packet-state.json
- Packet metadata log: ~/.cache/flash-elliot-widgets/packet-metadata.jsonl
- Shared telemetry snapshot: ~/.cache/flash-elliot-widgets/dashboard.json

Custom Conky configs are preserved during upgrades. Known unmodified version 2 configs are backed up to .pre-v3.bak and replaced with cache-backed layouts.

## Limitations and security notes

- The collector is local read-only telemetry. It does not change CPU frequencies, GPU clocks, kernel parameters, firewall policy, routes or security configuration.
- Local listening ports and process lists can be incomplete when procfs permissions restrict visibility.
- Docker/Podman details are shown only when the current user can query the local daemon. No container changes are made.
- bpftrace, perf, strace and Zeek are inventoried when installed; FLASH does not attach eBPF programs or system-wide tracing probes automatically.
- GPU metrics depend on available driver sysfs interfaces or nvidia-smi; missing metrics remain unavailable.
- Wayland panel placement is compositor-dependent. Xfce/X11 is the primary target.
- ChatGPT SDK integration has an upstream noncommercial-only license and account eligibility requirements.

## Uninstall

Keep user config/cache but remove the services and binaries:

\`\`\`bash
~/.local/bin/flash-elliot-desktop-widgets uninstall
\`\`\`

Remove local settings, packet metadata, encrypted OAuth state and provider API-key entries too:

\`\`\`bash
~/.local/bin/flash-elliot-desktop-widgets uninstall --purge
\`\`\`

APT packages and the system wireshark group remain installed because other applications may use them. The uninstaller does not remove other users from the capture group.
