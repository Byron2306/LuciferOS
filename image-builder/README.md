Image Builder for LuciferOS (Dig One AI)

This folder contains scripts and configuration for building a bootable Kali-based ISO/USB image with:
- Offline repository snapshot of this repo
- Interactive installer with optional automatic provisioning
- Full-disk LUKS encryption and gocryptfs for secrets
- Firstboot provisioning hooks to install the stack and enable services

Usage
1. Place a copy of the repository snapshot under image-builder/out/repo.tar.gz
2. Run ./scripts/build_iso.sh

Notes
- This is scaffolding. The scripts require a host with qemu, live-build, and packer installed.
- CI runners need nested virtualization or privileged Docker-in-Docker to test the builds.
