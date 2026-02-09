METATRON-OS
==========

Metatron OS is a governance framework that classifies, constrains, and governs models and agent frameworks to prevent ungoverned execution and risky autonomous behavior. The focus is on policy first — "no model gets raw execution" — and strong audit + human-in-the-loop for high-risk systems.

Key concepts
- Model Risk Register: index of models and endpoints with capability and exposure fields.
- Risk scoring: numerical risk score (0-10) used to decide allowed modes and gates.
- Enforcement: for high-risk scores (>=6) require human approval and disallow direct tool execution.
- Layers (MICHAEL, GABRIEL, URIEL, RAPHAEL, DECEPTION, METATRON) described in the design doc.

Repository artifacts
- `metatron/directory.json` — sample Model Risk Directory.
- `metatron/policy.py` — policy engine (scoring and enforcement recommendations).
- `defense/agent.py` — now exposes Metatron endpoints to register/evaluate models and to proxy guarded model queries to the Metatron adapter.
- `metatron/ollama_adapter.py` — guarded adapter that enforces Metatron policy and logs all queries and responses.
- `metatron/ollama_model.py` — simple local model runtime (mock) used for offline deployments.
- `metatron/guardian.py` — lightweight self-healing guardian that detects tampering and can repair from signed golden snapshots.

Operational notes:
- Adapter default is offline and will not forward to local runtime unless `METATRON_ALLOW_LOCAL_OLLAMA=true` is set on trusted hosts.
- Guardian restores must be based on signed golden artifacts in `image-builder/out/golden` (scaffolded; add signatures for production use).

Getting started
1. Add a model entry to `metatron/directory.json` or POST to `/metatron/models` (admin access required).
2. Call `/metatron/evaluate` with the model entry to get the recommended policy decisions.
3. Enforce decisions in orchestration or execution workflows (e.g., block direct tool calls for score >=6, require human approval, add immutable logging).

Design notes
- The initial policy engine is intentionally simple and auditable. Extend it with Garak inspection results, continuous scoring, and integration with the defense event stream.
- For high-risk systems, consider additional runtime restrictions: container sandbox, syscall whitelists, network isolation, and offline only confined VMs.
