#!/bin/sh
set -e

# Simple host-side check to confirm service responds
if command -v curl >/dev/null 2>&1; then
  curl -sSf http://localhost:5000/ | grep -q '"status"\s*:\s*"ok"'
  echo "Service OK"
else
  echo "curl not installed on host; please run: curl -s http://localhost:5000/" >&2
  exit 2
fi
