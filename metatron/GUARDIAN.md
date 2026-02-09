Guardian (Self-Healing Kernel) Design

Purpose
- Keep a minimal, auditable service that monitors critical files and can restore them from a signed golden snapshot.

Behavior
- Periodic integrity checks (sha256) for a list of critical paths.
- If tampering or deletion is detected, write an immutable event to the actions log and optionally trigger an automatic restore from `image-builder/out/golden`.
- Restores require a golden snapshot file present and are recorded in the audit log.

Operational notes
- For production, sign golden snapshots and verify signatures during repair.
- Limit repair rates and require human approval for major restores.
- Integrate guardian events with the defense agent so suspicious tampering raises high-severity recommendations.

Endpoints
- GET /guardian/status — returns checksums and state
- POST /guardian/repair {path: <critical path>} — attempt a repair (admin-only)

Deployment
- Service image: `metatron-guardian` (built from `metatron/Dockerfile.guardian`)
- Mount golden snapshot at `/opt/golden` and keep it read-only in the container

Testing
- Drop a modified file in the repo, run guardian, observe a logged tamper event, and trigger `repair` to restore from golden snapshot.
