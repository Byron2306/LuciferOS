Metatron Local Ollama (Secure, Offline)

This document describes the secure local Ollama scaffold included in the repository and steps for hardening.

Design
- The local model runs as an internal-only service within the `metatron_internal` Docker network.
- The `metatron-adapter` is the only service that forwards prompts to the local model; it enforces Metatron policy and logs all queries and responses to the actions log.
- The `metatron-guardian` monitors critical files and can restore from a signed golden snapshot.

Hardening checklist
- Run the model with `network: metatron_internal` (internal-only). Do not connect that network to the Internet.
- Run the model as a non-root user and remove unnecessary capabilities.
- Sign model artifacts and golden snapshots (GPG/cosign) and enable verification in `guardian.repair` (future enhancement).
- Audit logs (append-only) should be exported to an external immutable sink (UR I E L) when available.

Usage
- Start services: `docker compose up -d metatron-ollama metatron-adapter metatron-guardian` (requires docker-compose v2+)
- Query via defense agent proxy: `POST /metatron/ollama/query` with admin Authorization header
- Trigger repair: `POST /guardian/repair` to instruct guardian to restore from `image-builder/out/golden` (admin-only)

Testing
- Use `scripts/test_ollama_adapter.sh` and `scripts/test_guardian.sh` to run quick local checks (they start locally if possible).