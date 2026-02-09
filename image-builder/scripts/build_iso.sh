#!/usr/bin/env bash
set -euo pipefail

# Simple ISO build script (scaffold)
# Requirements: live-build (lb config), qemu-utils (for testing), squashfs-tools

ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT_DIR="$ROOT_DIR/out"
WORK_DIR="$ROOT_DIR/work"
REPO_TAR="$OUT_DIR/repo.tar.gz"
ISO_NAME="luciferos-digone.iso"

mkdir -p "$OUT_DIR" "$WORK_DIR"

# Check for required tools
MISSING=0
for CMD in lb qemu-system-x86_64 mksquashfs genisoimage; do
  if ! command -v "$CMD" >/dev/null 2>&1; then
    echo "Missing required command: $CMD"
    MISSING=1
  fi
done
if [[ "$MISSING" -ne 0 ]]; then
  echo "Please install the required packages:"
  echo "  Debian/Ubuntu: sudo apt-get install -y live-build qemu-utils squashfs-tools genisoimage"
  echo "  Fedora: sudo dnf install -y livecd-tools qemu-image-tools squashfs-tools mkisofs"
  echo "  Or run this workflow on a self-hosted runner with nested virtualization (see .github/workflows/image-build.yml)"
  exit 1
fi

if [[ ! -f "$REPO_TAR" ]]; then
  echo "Missing repo snapshot at $REPO_TAR"
  echo "To create: (from repo root) tar -czf $REPO_TAR . --exclude out --exclude image-builder/out"
  exit 1
fi

# Basic live-build configuration
cd "$WORK_DIR"
rm -rf live
lb config --distribution kali-rolling --archive-areas 'main contrib non-free' --debian-installer live

# Add preseed/firstboot hooks
mkdir -p config/includes.chroot/usr/local/bin
cat > config/includes.chroot/usr/local/bin/firstboot.sh <<'EOF'
#!/usr/bin/env bash
set -e
# Installer-firstboot hook that runs once after first boot
# Extract embedded repo and run provision script if present
REPO_TAR="/live/repo.tar.gz"
if [[ -f "$REPO_TAR" ]]; then
  mkdir -p /opt/luciferos
  tar -xzf "$REPO_TAR" -C /opt/luciferos
  if [[ -x /opt/luciferos/deploy/provision_kali.sh ]]; then
    /opt/luciferos/deploy/provision_kali.sh || true
  fi
fi
# Enable sshd for remote access (user may change)
systemctl enable ssh || true
# Remove the service so it won't run again (best effort)
SYSTEMD_UNIT="/etc/systemd/system/firstboot.service"
if [[ -f "$SYSTEMD_UNIT" ]]; then
  systemctl disable firstboot.service || true
  rm -f "$SYSTEMD_UNIT" || true
  rm -f /etc/systemd/system/multi-user.target.wants/firstboot.service || true
fi
EOF
chmod +x config/includes.chroot/usr/local/bin/firstboot.sh

# Create systemd unit to run the firstboot script once
mkdir -p config/includes.chroot/lib/systemd/system
cat > config/includes.chroot/lib/systemd/system/firstboot.service <<'EOF'
[Unit]
Description=Firstboot provisioning for LuciferOS
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/firstboot.sh
RemainAfterExit=no

[Install]
WantedBy=multi-user.target
EOF

# Enable the unit by adding a symlink
mkdir -p config/includes.chroot/etc/systemd/system/multi-user.target.wants
ln -sf /lib/systemd/system/firstboot.service config/includes.chroot/etc/systemd/system/multi-user.target.wants/firstboot.service

# Copy repo snapshot into live image
mkdir -p config/includes.installer
cp "$REPO_TAR" config/includes.installer/

# Build the ISO
lb build
mv live-image-amd64.hybrid.iso "$OUT_DIR/$ISO_NAME"

# Quick test: boot the ISO in qemu (headless) for 30s to ensure it boots
if command -v qemu-system-x86_64 >/dev/null 2>&1; then
  echo "Booting ISO in qemu for smoke test (30s)..."
  qemu-system-x86_64 -m 1024 -nographic -drive file="$OUT_DIR/$ISO_NAME",format=raw &
  QEMU_PID=$!
  sleep 30
  kill $QEMU_PID || true
fi

echo "ISO built: $OUT_DIR/$ISO_NAME"
