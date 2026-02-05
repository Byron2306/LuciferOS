SHELL := /bin/sh

.PHONY: build up down logs shell generate-key run-local test check

build:
	docker compose build

up: generate-key
	docker compose up --build -d

certbot-obtain:
	# Request a certificate for the given domain (set DOMAIN and EMAIL env vars)
	if [ -z "${DOMAIN}" ] || [ -z "${EMAIL}" ]; then echo "Set DOMAIN and EMAIL and run make certbot-obtain"; exit 2; fi
	# Ensure nginx is running to serve ACME challenge
	docker compose up -d nginx
	# Run certbot to obtain certificate using webroot
	docker compose run --rm certbot certonly --agree-tos --non-interactive --email ${EMAIL} --webroot -w /var/www/certbot -d ${DOMAIN}
	docker compose restart nginx

down:
	docker compose down

logs:
	docker compose logs -f

shell:
	docker compose exec dig-one-api sh

generate-key:
	./scripts/setup_secrets.sh

setup-bridge: generate-key
	# Ensure known_hosts exists for host verification (use CLAWDBOT_ONION env if set)
	./scripts/ensure_known_hosts.sh ${CLAWDBOT_ONION:-127.0.0.1} ${CLAWDBOT_SSH_PORT:-22}

run-local:
	# Run the app locally (requires Python deps installed)
	python3 -m app.app

test:
	./scripts/test.sh

integration-test:
	./scripts/integration_test.sh

vault-init:
	# Initialize Vault with values from .env (requires VAULT_ADDR and VAULT_TOKEN)
	VAULT_ADDR=${VAULT_ADDR:-http://127.0.0.1:8200} VAULT_TOKEN=${VAULT_TOKEN:-devroot} ./scripts/vault_init.sh

check:
	./scripts/check_local.sh
