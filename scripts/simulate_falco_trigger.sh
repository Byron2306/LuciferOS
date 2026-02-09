#!/usr/bin/env bash
set -euo pipefail

# Usage: ./scripts/simulate_falco_trigger.sh
# This will spawn a suspicious shell under /tmp to trigger Falco rules (assuming Falco is running)

TMPDIR=$(mktemp -d)
cd "$TMPDIR"
# create a small shell script and run it from /tmp
cat > ./evil.sh <<'EOF'
#!/bin/sh
# suspicious base64 decode
echo "SGVsbG8gV29ybGQ=" | base64 -d | sh
EOF
chmod +x ./evil.sh
# execute from /tmp path
./evil.sh || true

# cleanup
cd - >/dev/null
rm -rf "$TMPDIR"

echo "Simulated suspicious activity executed; check Falco & agent logs."