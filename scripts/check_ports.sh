#!/usr/bin/env bash
# Simple port check helper for Metatron services
# Usage: ./scripts/check_ports.sh
set -euo pipefail
PORTS=(5000 5001 5002 5010 5011 6379 9200 5601)
INFO="\nChecking local TCP listeners and test HTTP endpoints (if applicable)\n"
echo -e "$INFO"
command -v ss >/dev/null 2>&1 || command -v netstat >/dev/null 2>&1 || command -v lsof >/dev/null 2>&1 || { echo "No ss/netstat/lsof installed; install util-linux / net-tools / lsof"; exit 1; }
for p in "${PORTS[@]}"; do
  echo -n "Port $p: "
  # try ss/netstat/lsof to see if something is listening
  if command -v ss >/dev/null 2>&1; then
    ss -lnt | awk -v port=":$p" '$0 ~ port {print "LISTEN"; found=1} END{if(!found) print "inactive"}'
  elif command -v netstat >/dev/null 2>&1; then
    netstat -lnt | awk -v port=":$p" '$0 ~ port {print "LISTEN"; found=1} END{if(!found) print "inactive"}'
  else
    lsof -iTCP -sTCP:LISTEN -P -n | grep -q ":$p" && echo "LISTEN" || echo "inactive"
  fi
  # If it's an HTTP port, try a quick curl
  if [ "$p" -eq 5000 ] || [ "$p" -eq 5001 ] || [ "$p" -eq 5010 ] || [ "$p" -eq 5002 ]; then
    printf "  (http) "
    curl -sS --max-time 2 -I http://127.0.0.1:$p/ 2>/dev/null | head -n 1 || echo "no-http"
  fi
done

cat <<'EOF'

If services are running locally but not reachable remotely:
- In Codespaces: use the "Ports" panel and click "Forward" for each port.
- In remote servers: ensure firewall allows the port (ufw/iptables) and that the service binds to 0.0.0.0, not 127.0.0.1.
- For safe public exposure, use a secure tunnel (ngrok/cloudflared) or place services behind a reverse proxy with auth (do NOT expose raw services to the public internet).

Sample ngrok usage (install ngrok and set your auth token):
  ngrok http 5000 --log=stdout
or create multiple tunnels via ngrok config for several ports.

To add a secure reverse SSH tunnel from a public bastion:
  ssh -R 80:localhost:5000 user@bastion.example.com

EOF
