# Metatron OS — Operations Runbook (Quickstart & Hardening)

## Quickstart (local dev)
1. Ensure Python venv dependencies are installed:
   ./.venv/bin/python3 -m pip install -r requirements.txt
2. Start core services (prefer one shell per service or use tmux):
   ./.venv/bin/python3 app/app.py &
   ./.venv/bin/python3 defense/agent.py &
   ./.venv/bin/python3 metatron/ollama_adapter.py &
   ./.venv/bin/python3 metatron/ollama_model.py &
   ./.venv/bin/python3 metatron/guardian.py &
3. Validate listening ports:
   ./scripts/check_ports.sh
4. If you need external access (demo):
   - Use Codespaces port-forwarding (Ports panel) and forward 5000 and 5001
   - Or run a secure tunnel (ngrok):
     NGROK_AUTH_TOKEN=<token> ngrok http 5000 --log=stdout
   - Or run cloudflared login and then: PORT=5000 ./scripts/cloudflared_tunnel.sh

## Safe Public Exposure (recommended)
- Never expose raw services. Always place behind an authenticated reverse proxy (Nginx + mTLS + OAuth). If tunneling for demos, use ephemeral tunnels and rotate tokens.

## Start/Stop services
- Start service: `./.venv/bin/python3 app/app.py &`
- Stop all: `pkill -f "python .*app/app.py" || true; pkill -f "python .*defense/agent.py" || true` etc.

## Maintenance tasks
- Rotate admin/API tokens and set `CLAWDBOT_ENFORCE_ADMIN_TOKEN=true` and `CLAWDBOT_ENFORCE_API_KEY=true` once new tokens are in place.
- Periodic integrity: `python metatron/guardian.py --verify` (or call `/guardian/status` HTTP endpoint)
- Log rotation & signing: rotate `data/logs/defense.log` daily and sign with COSIGN/GPG.

## Troubleshooting
- `Address in use` on startup: find and kill process using the port via `ss -lntp` or `lsof -i :5000` then restart.
- Missing dependencies: activate venv and install requirements.

## Hardening checklist (ops)
- Enable Vault for secrets and remove default tokens
- Deploy Redis/Elasticsearch behind firewall and set `REDIS_URL` and `ELASTIC_URL`
- Add seccomp profile to adapters and model containers
- Configure firewall rules to restrict access to ports
- Add audit log signing & offsite backups

## Contact & Escalation
- For suspected malicious activity, preserve logs and evidence bundle, notify security team and legal counsel before external reporting.
