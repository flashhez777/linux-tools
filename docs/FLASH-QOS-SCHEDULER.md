# FLASH Autonomous Network QoS Scheduler

## Purpose

FLASH provides an offline, systemd-managed Linux traffic scheduler for Kali Linux and Debian/Ubuntu-family systems. It uses Linux traffic control (tc), CAKE when the running kernel exposes sch_cake, and fq_codel as a safe queue-management fallback.

The service observes per-interface byte counters, qdisc backlog, and periodic ICMP probe latency. Its in-repository **FLASH QoS Local Reasoning Engine** selects one of four bounded profiles:

| Profile | Selection evidence | CAKE tin policy |
|---|---|---|
| interactive | Elevated queue backlog or elevated probe latency during traffic | diffserv4 |
| balanced | Moderate measured traffic | diffserv4 |
| bulk | Sustained high throughput without a latency-pressure signal | besteffort |
| idle | Traffic below the active-transfer threshold | besteffort |

Two consecutive samples are required to switch profiles. This dampens transient changes and prevents rapid qdisc reconfiguration.

## Local decision engine and LLM boundary

All decision code is in flash-qos-scheduler.py. It runs locally, uses explicit telemetry features and a deterministic scoring policy, emits confidence and human-readable reasons, and has no model downloads, external inference service, OpenAI API, Ollama dependency, or telemetry upload.

This is a constrained domain-specific policy model, **not a general-purpose pretrained generative LLM**. A genuine general-purpose LLM requires trained model weights and an inference runtime; relabeling a rule-based scheduler as one would be misleading. For this task, a small offline policy model is more predictable and auditable for privileged network changes.

## Install

    curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-qos-scheduler.sh | sudo bash

Check service and live decisions:

    sudo flash-qos-scheduler status
    sudo systemctl status flash-qos-scheduler
    sudo journalctl -u flash-qos-scheduler -f

## Bandwidth configuration

The default configuration is /etc/default/flash-qos-scheduler:

    FLASH_QOS_UPLOAD_KBIT=0
    FLASH_QOS_DOWNLOAD_KBIT=0
    FLASH_QOS_ENABLE_DOWNLOAD=1
    FLASH_QOS_POLL_INTERVAL=5
    FLASH_QOS_PROBE_INTERVAL=15
    FLASH_QOS_PROBE_HOST=1.1.1.1

A rate of 0 means no fixed rate is imposed. CAKE can still provide fair queueing and queue management. Do not invent a WAN limit: measure the sustainable throughput of the connection and configure a conservative value below it. Example values below are illustrative, not measurements:

    FLASH_QOS_UPLOAD_KBIT=18000
    FLASH_QOS_DOWNLOAD_KBIT=85000
    FLASH_QOS_ENABLE_DOWNLOAD=1

Then restart:

    sudo systemctl restart flash-qos-scheduler

Upload queue management is automatic only when the default route uses an unconfigured kernel-default root identity (noqueue 0: or fq_codel 0:). Custom root qdiscs and other handles—including custom fq_codel instances and mq hierarchies—are preserved. Download shaping separately skips interfaces that already have an ingress or clsact qdisc.

Fresh installs enable download shaping automatically when the interface passes the ownership checks. Set FLASH_QOS_ENABLE_DOWNLOAD=0 to disable it. With FLASH_QOS_DOWNLOAD_KBIT=0 (the default), CAKE uses its native autorate-ingress estimator; a positive rate selects fixed-rate shaping instead. CAKE describes autorate-ingress as estimating capacity from traffic arriving at the qdisc and notes it is most useful on variable-rate links, cannot estimate a bottleneck farther downstream, and is not supported by cake_mq. It requires sch_cake, ifb, and an interface without an existing ingress/clsact qdisc. FLASH creates the uniquely named flashqos0 IFB and an ingress redirect only after checking those conditions. If setup is unavailable, download shaping is skipped without disabling upload management.

## Service behavior and boundaries

- Runs as root with only CAP_NET_ADMIN and CAP_NET_RAW in its systemd capability set.
- Automatically detects the interface selected by the default route and notices route changes.
- Uses no custom kernel module, packet sniffer, payload inspection, process injection, or raw packet rewriting.
- Does not alter TCP congestion control, socket buffers, sysctls, MTU, DNS, firewall rules, VPN configuration, NetworkManager settings, or other network managers.
- Uses existing DSCP markings for CAKE's diffserv4 tins; it does not mark traffic or claim application-level identification.
- Does not promise higher ISP bandwidth. QoS allocates a constrained bottleneck more fairly and can reduce queue delay; it cannot exceed the ISP, Wi-Fi, modem, or remote-server limits.
- If another service changes a qdisc/redirect while FLASH is running, ownership checks make FLASH relinquish control rather than overwrite the changed configuration.

## Restore and uninstall

Stop the service to restore its owned qdiscs:

    sudo systemctl stop flash-qos-scheduler

Uninstall the service and executable while retaining the configuration file:

    curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-qos-scheduler-uninstall.sh | sudo bash

The service records its original supported root qdisc class. On restore it removes only a qdisc that still matches FLASH ownership and returns the interface to the saved supported default class. Download redirect removal is conditional on the live filter still redirecting to flashqos0. Existing non-FLASH qdiscs and filters are left untouched.

## Troubleshooting

    sudo journalctl -u flash-qos-scheduler -b --no-pager
    tc qdisc show
    tc -s qdisc show
    ip -details link show

If CAKE is unavailable, check whether the running kernel provides sch_cake. If a custom qdisc is already installed by another tool, FLASH intentionally reports that it is preserving that configuration.
