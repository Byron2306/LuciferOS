Minimal scaffold for a containerized API with Tor (proof-of-concept)

Overview
- The container runs Tor and a minimal Flask API. The app's outbound HTTP(s) can be routed through the bundled Tor SOCKS proxy (`127.0.0.1:9050`). This repository provides a starting point — review and harden before production use.

Quick start (requires Docker and Docker Compose):

```bash
# build and start the service
docker compose up --build -d

# view logs
docker compose logs -f dig-one-api

# stop and remove containers
docker compose down
```

Verify the app

```bash
# from host: should return {"status":"ok"}
curl -s http://localhost:5000/
```

Web chat UI

```bash
# Open the web chat UI in your browser after bringing the stack up:
#  - http://localhost:5000/  (also available at /chat)
```

Notes on accessibility

- If you're running this in a VS Code devcontainer or Codespace, make sure port 5000 is forwarded/previewed to your host (see Ports panel in VS Code or make sure `forwardPorts` includes `5000` in `.devcontainer/devcontainer.json`).
- To expose the app from a remote machine via SSH tunnel, you can run on your local machine:

```bash
ssh -L 5000:127.0.0.1:5000 user@remote-host
# then open http://localhost:5000/
```

- To run directly on your workstation (no container), install the Python requirements and run locally:

```bash
pip install -r app/requirements.txt
python3 app/app.py
# then open http://localhost:5000/
```

Developer & test hooks

- You can override the SSH key the bridge uses with `CLAWDBOT_SSH_KEY=/path/to/key`.
- For offline/local testing (no Docker/SSH), enable `CLAWDBOT_LOCAL_EXEC=true` and set `CLAWDBOT_REMOTE_CMD` to a harmless command (e.g. `echo "OK from mock"`) and then call the API to validate behavior:

```bash
# run app with local-exec enabled and a mock remote command
CLAWDBOT_LOCAL_EXEC=true CLAWDBOT_REMOTE_CMD='echo "OK from mock"' python3 app/app.py
# then test the API
curl -H "X-API-Key: changeme" -X POST -d '{"message":"hello"}' http://127.0.0.1:5000/api/chat
```

- A diagnostics endpoint `/bridge/debug` is available (only expose locally) that shows which key is used and other useful details:

```bash
curl http://127.0.0.1:5000/bridge/debug | jq .
```

Setup known_hosts (recommended, non-stale)

- To securely enable host-key verification (recommended), run:

```bash
# generate SSH key pair for the bridge if missing
make generate-key

# fetch and write the host key into ./secrets/known_hosts (replace <host> and <port> as needed)
./scripts/ensure_known_hosts.sh <host-or-onion> <port>

# Or run the Make helper (uses CLAWDBOT_ONION env if set):
CLAWDBOT_ONION=yourhiddenservice.onion make setup-bridge
```

Production notes & .env

- Copy the example `.env.example` to `.env` and update secrets before launching in production. Important variables:
  - `REDIS_PASSWORD`: strong password used for Redis auth (rate-limiter storage).
  - `CLAWDBOT_API_KEY`, `CLAWDBOT_ADMIN_TOKEN`, `CLAWDBOT_UI_TOKEN`: set strong values and rotate periodically.

Secure secrets with encryption

- You can keep the plaintext secrets folder (`./secrets`) on an encrypted mount using `gocryptfs`.

```bash
# install gocryptfs (OS-dependent; e.g., apt install gocryptfs)
# initialize the encrypted store (you will be prompted for a password):
./scripts/setup_encrypted_secrets.sh --init

# mount the store (use --password-env if you prefer non-interactive)
./scripts/setup_encrypted_secrets.sh --password-env SECRETS_PASSWORD

# after mount, ./secrets will be the plaintext view and will be used by Docker compose
```

Mount & systemd on a VM

- The repo includes a systemd unit `deploy/secrets-mount.service` which will attempt to run the same helper script on boot using env `SECRETS_PASSWORD` (set in `/etc/environment` or a `/etc/default/` file). After enabling the secret mount the `deploy/dig-one-api.service` is configured to `Require=` that unit so the stack won't start without secrets available.

Automatic secrets initialization during VM provisioning

- When running `deploy/provision_kali.sh` you can ask the provisioner to automatically initialize encrypted secrets and wire them into systemd by passing the `--init-secrets` flag as the third parameter.

```
# Run provisioning and initialize encrypted secrets:
sudo ./deploy/provision_kali.sh yourdomain.example you@example.com --init-secrets
```

- The script will:
  - generate a random `SECRETS_PASSWORD` and write `/etc/default/dig-one` (mode 600)
  - call `./scripts/setup_encrypted_secrets.sh --password-env SECRETS_PASSWORD --init` to initialize the encrypted store
  - enable and start `secrets-mount.service` so the encrypted `./secrets` is mounted before the stack starts

This gives you a fully-automated provisioning flow that ensures secrets are encrypted, mounted at boot, and available to the application securely.

Quick setup with a local VM (Vagrant)

- If you don't have a VM yet, you can spin one up locally with Vagrant + VirtualBox (or another provider supported by Vagrant). This will create a Kali-like VM, sync the repo into `/vagrant`, and run the provisioner there.

```bash
# Start a local Kali VM and run the provisioner (skips Let's Encrypt by default)
./scripts/init_vm.sh

# To also initialize encrypted secrets during provisioning:
./scripts/init_vm.sh localhost root@localhost --init-secrets
```

- The Vagrant VM forwards ports so you can access the services on the host:
  - API: http://localhost:5000
  - HTTP (nginx): http://localhost:8080
  - HTTPS (nginx): https://localhost:8443 (certificate not issued by default in local VM)

- If you want to obtain a real certificate, re-run `deploy/provision_kali.sh` on a host with a public domain (or set DOMAIN/EMAIL and re-run certbot steps).

Notes
- The Vagrantfile uses `kalilinux/rolling` and provisions by invoking `deploy/provision_kali.sh` with `--skip-cert` by default (useful for local testing). If you want certs in the VM, pass `--skip-cert` off and ensure DNS/public port reachability.
- Vagrant requires VirtualBox (or another provider) installed locally.

---

## Defense & AI-assisted triage (OpenClaw) 🛡️

This repository includes a baseline defense stack that integrates sensors and a minimal OpenClaw defense agent for AI-assisted triage (suggest-only by default).

### Metatron OS: Model Risk Governance

This repo also contains an initial Metatron policy engine and a Model Risk Directory to classify and govern model endpoints and agentic frameworks. See `METATRON-OS.md` for the design and `metatron/directory.json` and `metatron/policy.py` for an executable example of the Metatron decision engine. Use the defense agent API endpoints `/metatron/models` (GET/POST) and `/metatron/evaluate` (POST) to register and evaluate models.

#### Local Ollama & Guardian (scaffold)

- Run the mocked local model and adapter locally for testing (example):

  python3 metatron/ollama_model.py &
  python3 metatron/ollama_adapter.py &

- Adapter listens on `127.0.0.1:5010` by default; it enforces Metatron policies and returns guarded responses. To permit the adapter to forward to the local model runtime, set `METATRON_ALLOW_LOCAL_OLLAMA=true` in the environment.

- Guardian runs a background monitor and exposes `/guardian/status` and `/guardian/repair` endpoints on `127.0.0.1:5011`.

- Test using the included script: `./scripts/test_ollama_adapter.sh` (requires `curl` and `jq`).

What's included:
- Falco (runtime syscall rules) — detects suspicious process activity and posts events to the OpenClaw agent.
- Suricata (network IDS placeholder) — captures network events and writes to `/var/log/suricata/eve.json` (filebeat/logstash can ingest).
- `defense/agent.py` — a small Flask service that accepts Falco webhooks, creates recommendations, stores them in Redis, indexes to Elasticsearch (if available), and exposes endpoints to list and approve recommendations.
- Simulation & tests: `scripts/simulate_falco_trigger.sh` and `scripts/defense_integration_test.sh` for exercising the flow locally.

Quick usage (development):

```bash
# bring up agent + falco + (other services as needed)
docker compose up -d dig-one-agent falco

# simulate a suspicious action
./scripts/simulate_falco_trigger.sh

# view recommendations
curl http://127.0.0.1:5001/defense/recommendations | jq .

# approve a recommendation (use admin token)
curl -X POST -H "Authorization: Bearer ${CLAWDBOT_ADMIN_TOKEN:-changeme_admin}" -H "Content-Type: application/json" -d '{"id":"<rec-id>", "by":"you@example.com"}' http://127.0.0.1:5001/defense/approve

# run the integration test
make defense-integration-test
```

Safety & production notes
- The default agent operates in **suggest-only** mode — approvals are recorded but no destructive remediation happens automatically.
- For automated remediation you must enable explicit approval workflows, strict RBAC and audit logging, and staging/Simulate mode tests.
- A multi-approver flow is implemented: approvals are stored in Redis under `defense:approvals:<rec_id>`. Set `REQUIRED_APPROVALS` to control how many approvals are required.
- To enable auto-remediation set `ALLOW_AUTO_REMEDIATE=true` and to actually perform actions set `PERFORM_ACTIONS=true` (safe-by-default: dry-run unless `PERFORM_ACTIONS=true`).
- This baseline is intended as a starting point. I implemented:
  - **ClamAV** service in `docker-compose.yml` and `scan_helpers` now uses `docker compose run clamav` fallback to perform scans when host `clamscan` is unavailable.
  - **Expanded YARA rules** in `defense/yara/` and tests in `scripts/yara_rules_test.sh`.
  - **UI integration**: scan buttons and results are shown in the admin UI (`/` -> chat) and call the agent via `/defense/proxy/scan_exec`.
  - **CI**: the compose integration workflow now runs a defensive scan smoke test.

Next suggestions:
- Enable ClamAV service for CI (`docker compose up -d clamav`) so scans run in CI.
- Import the Kibana dashboard NDJSON into Kibana and add visualizations for scans, approvals, remediations.

Local, offline CI without GitHub

- If you don't want to push secrets to GitHub, run the local DIND-based CI helper which builds and runs the stack inside a Docker-in-Docker privileged container:

```bash
./scripts/ci_dind.sh
```

---

## Building an offline ISO / USB image (Kali-based)

This repository includes a minimal image builder scaffold to create a Kali-based live ISO with an embedded repo snapshot and a firstboot provisioning hook.

Quick steps (local build host with required tools):

```bash
# create repo snapshot (tar.gz)
make snapshot

# build the ISO (requires live-build, qemu, squashfs-tools)
make build-iso

# the ISO will be in image-builder/out/
```

CI note: building and testing the ISO in CI requires a self-hosted runner with nested virtualization or privileged Docker (label it with `qemu` to match the workflow).

Pre-deploy verification: image signature & SBOM ✅

- We sign images in CI using `cosign` (keyless OIDC) and generate an SBOM with `syft`. Before deploying or running images locally, verify the image signature and ensure there are no HIGH/CRITICAL vulnerabilities:

```bash
# verify a signed image and fail if HIGH/CRITICAL vulns are present
./scripts/verify_image_signing.sh ghcr.io/<owner>/<repo>/dig-one-api:ci

# or via Makefile (set IMAGE=...):
make verify-image IMAGE=ghcr.io/<owner>/<repo>/dig-one-api:ci
```

The GitHub workflows already include verification steps (signature + SBOM/vulnerability policy) so deploys will fail if policies are not met.

Runtime enforcement (optional)

- For defense-in-depth you can enforce signature and SBOM checks at container startup by setting the following environment variables when running the container/composition:

  - `CLAWDBOT_ENFORCE_IMAGE_SIGNATURE=true` — enable runtime verification
  - `IMAGE_REF=ghcr.io/<owner>/<repo>/dig-one-api:ci` — the image reference to verify

When enabled, the container will refuse to start if `cosign` verification fails or if `trivy` finds HIGH/CRITICAL vulnerabilities in the image.

- Or use the non-privileged local runner if you're on a host with Docker available:

```bash
./scripts/ci_local.sh
```

Local CI/testing (no GitHub)

- To validate the full stack locally (build images, run services, run integration test and a local Trivy scan):

```bash
# run the local CI runner
./scripts/ci_local.sh
```

- This allows you to test CI and security scanning without pushing to GitHub.

- Starting the full, hardened stack (with Redis + nginx + certbot):

```bash
cp .env.example .env
# Edit .env to set REDIS_PASSWORD and tokens
make up

# Obtain certificates for your domain (run on host with domain pointed to this machine)
DOMAIN=example.com EMAIL=you@example.com make certbot-obtain
```

- The systemd unit `deploy/dig-one-api.service` is provided as an example to run the stack on boot; it expects the repository to live at `/opt/LuciferOS`.

Deploying on a VM (Kali-like) with nginx + Let's Encrypt

- This repository runs as containers by default. For a secure production deployment you can run the stack with a containerized nginx + certbot setup (provided in `docker-compose.yml`).

  - Bring up the stack and get certificates:

  ```bash
  # bring up the stack (nginx+certbot services are included)
  make up

  # request a certificate for your domain (set env vars DOMAIN and EMAIL)
  DOMAIN=yourdomain.example EMAIL=you@your-email.com make certbot-obtain
  ```

  - `certbot` container runs periodic renewals and reloads nginx when certs are renewed. The nginx service listens on ports 80/443 and proxies to `dig-one-api` internally.

  - For VM-based deployment see `deploy/provision_kali.sh` which automates installing Docker, nginx and certbot and then calls the containerized stack.

- The provision script will:
  - install Docker, Docker Compose, nginx and certbot
  - install an nginx site at `/etc/nginx/sites-available/dig-one` that proxies to `127.0.0.1:5000`
  - call `certbot --nginx` to obtain and install certificates for your domain
  - enable and start the `dig-one-api` systemd unit so the stack starts at boot

Notes & requirements
- The domain you provide must resolve to the VM's public IP and ports 80/443 must be reachable for Let's Encrypt HTTP challenge to succeed.
- If you prefer containerized nginx and automated certificate containers, I can add that variant instead (nginx+certbot containers).
Notes:
- The script will try plain `ssh-keyscan`, `torsocks ssh-keyscan` (for .onion), and a `docker exec mock-wsl` fallback when appropriate. Place the resulting `./secrets/known_hosts` file into your repo and it will be mounted into the container at `/run/secrets/known_hosts` automatically.
- If you want automatic refresh, run the script periodically (cron/systemd timer) or call it during container startup by setting `CLAWDBOT_ONION` and ensuring `CLAWDBOT_ENFORCE_HOSTKEY=true` (the entrypoint attempts a best-effort fetch on start).


Files created
- `app/app.py` - tiny Flask API
- `app/requirements.txt` - Python deps
- `docker/Dockerfile` - image that installs Tor + app
- `docker/entrypoint.sh` - starts Tor then the app
- `tor/torrc` - minimal Tor config
- `docker-compose.yml` - service definition

Useful commands inside the container

```bash
# open a shell in the running container
docker compose exec dig-one-api sh

# test outbound requests via Tor from inside the container
apk add --no-cache curl || true  # may or may not be available depending on base image
curl --socks5-hostname 127.0.0.1:9050 https://check.torproject.org/
```

Optional: systemd unit (host)

Create `/etc/systemd/system/dig-one-api.service` on the host to run the compose stack at boot. A sample unit has been added to the repo at `deploy/dig-one-api.service` — update `WorkingDirectory` to the repository path before enabling.

Example enablement on the host:

```bash
# copy the provided unit to systemd and enable
sudo cp deploy/dig-one-api.service /etc/systemd/system/dig-one-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now dig-one-api.service
```

Optional: LXC notes

- You can run this same Docker Compose setup inside a lightweight LXC container; create a privileged container with Docker support or use LXD and a profile that enables nesting.

Troubleshooting
- If Tor fails to start, check container logs: `docker compose logs dig-one-api` and inspect `/var/lib/tor` permissions.
- If outbound requests don't appear routed through Tor, ensure `HTTP_PROXY`/`HTTPS_PROXY` env vars are present and that the client honors them, or use `--socks5-hostname` with curl.

Security note
- This is a proof-of-concept. Do not expose the container to untrusted networks without additional hardening (networking, firewall, user privileges, secrets management, and service isolation).

Next steps
- Harden the image, add automated healthchecks, or provide an LXC template if you'd like me to continue.
Next steps
- Harden the image, add automated healthchecks, or provide an LXC template if you'd like me to continue.

Using Clawdbot over a WSL ↔ Tor bridge

This repo includes a protected bridge endpoint that will SSH to a Clawdbot CLI running on your WSL host via Tor.

1) On WSL (host):

```bash
# ensure SSH server is running and your WSL user accepts the public key
sudo apt install -y openssh-server tor
systemctl enable --now ssh tor

# create a Tor hidden service on WSL (edit /etc/tor/torrc)
# HiddenServiceDir /var/lib/tor/hidden_service_ssh
# HiddenServicePort 22 127.0.0.1:22
# restart tor then inspect /var/lib/tor/hidden_service_ssh/hostname for the onion address
```

To enable SSH host-key verification on the container side (recommended):

```bash
# on the WSL host, fetch the host key for the local SSH server
ssh-keyscan -p 22 127.0.0.1 > /tmp/wsl_ssh_key
# replace the host field with the onion address (example: abcd1234...onion)
# then copy the result to your repo secrets as known_hosts
sed "s/127.0.0.1/yourwslhiddenservice.onion/" /tmp/wsl_ssh_key > ./secrets/known_hosts
# mount ./secrets/known_hosts into the container (docker-compose already mounts ./secrets)
```

2) On host (or locally in repo), generate an SSH keypair for the container and copy the public key to WSL `~/.ssh/authorized_keys`:

```bash
mkdir -p ./secrets
# The container will auto-generate a key at ./secrets/clawdbot_key if one is not present.
# To pre-generate on the host instead run:
ssh-keygen -t ed25519 -f ./secrets/clawdbot_key -N ''
# then add ./secrets/clawdbot_key.pub contents to WSL user's ~/.ssh/authorized_keys
```

3) Configure and start the stack:

```bash
# edit docker-compose.yml environment values: CLAWDBOT_ONION (from WSL torrc hostname), CLAWDBOT_API_KEY
# The compose file mounts `./secrets` into the container at `/run/secrets` and persists the hidden service at `./data/tor_hidden_service`.
# If `./secrets/clawdbot_key` is missing, the container will generate it on first start and print the public key.
docker compose up --build -d
```

4) Use the protected endpoint from an authorized client (must include header `X-API-Key` matching `CLAWDBOT_API_KEY`):

```bash
curl -H "X-API-Key: changeme" -X POST http://localhost:5000/bridge/clawdbot
```

Security notes
- The container uses a mounted private key to SSH into your WSL host — keep `./secrets` protected and never commit private keys.
- The bridge requires `X-API-Key` to prevent unwanted execution; rotate and store the key securely.
- Verify and restrict the allowed remote command (`CLAWDBOT_REMOTE_CMD`) to a safe fixed command to reduce risk.

Persistence details
- Tor hidden service files (private key and hostname) are stored in `./data/tor_hidden_service` so the `.onion` identity persists across container restarts. Do not delete this directory if you want the same onion address.
- Clawdbot private key is stored in `./secrets/clawdbot_key` on the host and mounted read-write into the container at `/run/secrets/clawdbot_key`.

Host-key verification (recommended)

To avoid man-in-the-middle risks when SSHing over Tor, provide a `known_hosts` file to the container. Place your WSL host's SSH host key entry into `./secrets/known_hosts` and mount it (the compose file supports mounting `./secrets`). If `./secrets/known_hosts` is present, the container will verify the host key and prefer secure verification; otherwise it will fall back to disabling strict host checking (less safe) and log a warning to `./data/logs/bridge.log`.

Example to add the WSL host key (on WSL):

```bash
# On the WSL host, get the SSH host key in a format suitable for known_hosts.
# One simple way: on WSL run `ssh-keyscan -p 22 127.0.0.1 > known_tmp` and then replace the hostname with your onion address:
# sed -e "s/127.0.0.1/<your-onion-address>.onion/" known_tmp > ./secrets/known_hosts
```

Place the resulting `./secrets/known_hosts` file on the compose-mounted `./secrets` before starting the container to enable verification.
