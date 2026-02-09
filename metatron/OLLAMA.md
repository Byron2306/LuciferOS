Metatron Local Ollama (Design & Hardening)

Overview
- Provide a secure, hidden local model runtime ("LocalOllama") with a guarded adapter that enforces Metatron policy.
- Default: OFFLINE-only and no tool execution privileges. The adapter returns suggestions or plans and records immutable audit logs.

Deployment
- Services:
  - `metatron-ollama` (model runtime / mock): internal model service (no published ports).
  - `metatron-ollama-adapter` (adapter): policy-enforcing proxy bound to localhost only (127.0.0.1:5010 by default).
  - `metatron-guardian` (guardian): monitors critical files and can restore from signed golden snapshots.

Hardening
- Run the model as a non-root user and do not expose it to the host network. Adapter binds to localhost only.
- Keep `METATRON_OLLAMA_OFFLINE=true` to prevent accidental egress. Only set `METATRON_ALLOW_LOCAL_OLLAMA=true` on trusted hosts where Ollama runtime is guaranteed to be local.
- Record all queries and outputs to immutable logs and optionally forward to an external append-only sink (UR I E L) for tamper-evident storage.

Policy
- LocalOllama entry in `metatron/directory.json` uses `tool-suggest-with-approval` by default.
- The adapter enforces the Metatron policy engine before forwarding requests to the model and annotates responses with policy fields that require human approval when necessary.

Testing
- Run `./scripts/test_ollama_adapter.sh` to run a local adapter instance and verify policy enforcement and mock responses.

Notes
- This is a conservative scaffold. For production, sign model binaries and golden snapshots, enable GPG/cosign verification in the guardian, and consider kernel-level sandboxing (seccomp, namespaces) for added safety.
