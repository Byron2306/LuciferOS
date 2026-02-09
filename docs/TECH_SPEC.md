# METATRON·OS — Technical Specification (v0.1)

## Executive Summary
Metatron is a governance-first defensive control plane for AI-assisted operations. This build provides a guarded local model runtime (LocalOllama), a governance policy engine (Metatron), a defense agent (OpenClaw) performing detection/response workflows, and a web UI for human-in-the-loop review. The system emphasizes auditable, policy-enforced interactions and safe intelligence ingestion from vetted sources.

---

## Architecture Overview

Components:
- Web UI (Flask): `app/app.py` serves the operator UI and admin console.
  - Port: 5000 (HTTP)
  - Endpoints: `/` (chat UI), `/admin/metatron`, `/api/chat`, `/defense/proxy/*`, `/metatron/ollama/proxy`

- Defense Agent (OpenClaw): `defense/agent.py` handles sensor webhooks (Falco), recommendations, approvals, scans.
  - Port: 5001 (HTTP)
  - Key endpoints: `/defense/webhook`, `/defense/recommendations`, `/defense/approve`, `/defense/scan`, `/defense/scan_exec`, `/metatron/*`

- Metatron Adapter: `metatron/ollama_adapter.py` — guarded proxy in front of the local model runtime.
  - Port: 5010 (HTTP)
  - Enforces policy, sanitization, logs requests/responses to append-only actions log.

- Local Mock Model: `metatron/ollama_model.py` (example runtime) — /predict endpoint.
  - Port: 5002 (HTTP)

- Guardian: `metatron/guardian.py` — self-healing monitor and integrity checker.
  - Port: 5011 (HTTP)

- Scan helpers: `defense/scan_helpers.py` integrates YARA and ClamAV; falls back to container invocation when necessary.

- Data & Logs:
  - Audit log: `data/logs/defense.log` (append-only local audit of important actions)
  - Redis (optional) for ephemeral storage: default fallback to in-memory implementation when Redis unavailable
  - Elasticsearch / Kibana (optional) for analytics and dashboards

- CI & Build:
  - Image-builder (packer & scripts) to create a signed/verified golden artifact
  - QA scripts: `image-builder/scripts/qa_checks.sh`

---

## Required Ports (local dev)
- 5000 — Web UI (Flask) — admin & operator access
- 5001 — Defense Agent API
- 5002 — Local Model runtime (predict)
- 5010 — Metatron Adapter (policy-enforcing proxy)
- 5011 — Guardian
- 6379 — Redis (optional)
- 9200 — Elasticsearch (optional)
- 5601 — Kibana (optional)

Note: Ensure services bind to `0.0.0.0` for external access; restrict exposure via firewall and reverse proxy.

---

## Port Forwarding & Exposure Guidelines
1. Development (Local/Codespaces): forward required ports using the editor/IDE port-forward panel. Use the provided script `scripts/check_ports.sh` to validate listening status.
2. Controlled public exposure (for demos): use ephemeral, authenticated tunnels only (ngrok, cloudflared) and document tokens/key rotation.
3. Production: expose only through an authenticated reverse proxy (Nginx with mTLS + OAuth), enable IP whitelisting and WAF if internet-facing, or keep services internal and only accessible via VPN/bastion.

---

## Security Controls & Hardening (High Priority)
- Policy enforcement: `metatron/policy.py` controls allowed modes and scoring; high-risk models require human approval.
- Sanitization: adapter strips/flags executable instructions and replaces or redacts step-by-step operational advice for flagged responses.
- Auditing: immutable append-only logs in `data/logs/` and a separate `actions` log; ensure log integrity via periodic signed snapshots.
- Sandboxing: run adapters/models with strict seccomp profiles and least privilege; avoid granting network egress for untrusted models.
- Secrets: leverage Vault for CLAWDBOT and service credentials (helper exists to pull secrets if VAULT_ADDR/VAULT_TOKEN are set).
- CI gates: tests that prevent enabling `ALLOW_AUTO_REMEDIATE` or connecting to unvetted external models without multi-approver reviews.

---

## Threat Model (brief)
Threats considered:
- Model prompt injection (malicious prompts requesting network egress or tool execution)
- Rogue or compromised models leaking sensitive data
- Malicious actor using UI to trigger actions (mitigated via admin tokens and human approvals)

Mitigations:
- Policy-based mode enforcement, redaction of instructions, multi-approver flows, RBAC and audit logs.

---

## Operational & Compliance Notes
- Logging retention, secure storage, and WORM-like controls are recommended for legal and incident response needs.
- For law-enforcement interactions / automated reporting, build an evidence-preservation workflow with cryptographic signatures and legal review steps.

---

## Next Steps / Roadmap
- [x] UI: complete the review modal and immutable decision history.  
- [x] Safe intel ingestion: integrate MISP/VT feeds + normalization → human-reviewed rule suggestions.  
- [x] Honeypot/sink pipeline: design an isolated capture environment (air-gapped or strict egress) and instrument capture agents.  
- [x] Sandbox & seccomp: add hardened profiles for adapter/model containers and CI test to verify policy.  
- [x] Monitoring & dashboards: Kibana dashboards for Presence / Interventions / Policy actions; set up alerting channels.
- [x] Implement automated remediation workflows
- [x] Build evidence-preservation workflow with cryptographic signatures and legal review steps

---

## Files of interest (quick map)
- app/
  - `app.py`, `static/chat.html`, `static/metatron_admin.html`, `static/css/metatron.css`
- defense/
  - `agent.py`, `scan_helpers.py`, actions scripts under `defense/actions/`
- metatron/
  - `policy.py`, `directory.json`, `ollama_adapter.py`, `ollama_model.py`, `guardian.py`
- image-builder/
  - packer template, scripts, `qa_checks.sh`

---

For additions or formal handoff I can produce an ADR (architectural decision record) and a one-page runbook for operations. Let me know which deliverable you want first (Runbook / ADR / Exported Checklist for enterprise hardening).