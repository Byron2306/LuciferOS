#!/bin/sh
set -e

# Start the stack
docker compose up --build -d

echo "Waiting for service to become healthy..."
tries=0
while [ "$tries" -lt 30 ]; do
  status=$(docker inspect --format='{{.State.Health.Status}}' dig-one-api 2>/dev/null || echo unknown)
  if [ "$status" = "healthy" ]; then
    echo "Service healthy"
    break
  fi
  tries=$((tries+1))
  sleep 2
done

if [ "$status" != "healthy" ]; then
  echo "Service did not become healthy" >&2
  docker compose logs dig-one-api
  exit 1
fi

echo "Checking root endpoint"
docker compose exec dig-one-api sh -c "curl -sS http://127.0.0.1:5000/ || exit 1"

echo "Checking Tor via check.torproject.org (may take a moment)"
docker compose exec dig-one-api sh -c "curl --socks5-hostname 127.0.0.1:9050 -sS https://check.torproject.org/ | sed -n '1,120p' || true"

echo "Done."
