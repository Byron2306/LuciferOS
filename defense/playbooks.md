# OpenClaw Defense Playbooks (baseline)

This file contains minimal, safe playbooks for common detected scenarios. These playbooks are intentionally conservative and assume **human approval** before any destructive action.

1) Suspicious process execution (e.g., reverse shell, base64+sh)
  - Recommendation: "Isolate process for manual inspection"
  - Steps:
    - `ps aux | grep <pid>`
    - Gather binary: `gcore <pid>` (if available) and copy the file for analysis
    - Snapshot network connections: `ss -tnp` and netstat outputs
    - If confirmed malicious: `kill -STOP <pid>`; move binary to quarantine dir and keep copies for forensics

2) Data exfil attempt (large outbound connections)
  - Recommendation: "Block/Limit outbound host IP; capture pcap"
  - Steps:
    - Trigger network capture `tcpdump -w /tmp/exfil-<id>.pcap host <ip>`
    - Limit traffic via iptables (suggest rule shown in remediation UI)

3) Rogue Wi-Fi / ARP anomalies
  - Recommendation: "Mark as suspicious; human review"
  - Steps:
    - Gather AP info, clients, and MAC/SSID
    - If confirmed, isolate host from Wi-Fi or switch to alternate network

Notes
- All playbooks only **suggest** actions; the defense agent records approvals and logs to `/var/log/defense.log`.
- For automated remediation, we must add explicit approval + safety checks and rollback steps.
