Packer templates for building LucifierOS images (Kali live ISO + installer)

This folder will contain Packer templates that automate QEMU builds and produce a reusable ISO or QCOW2.

Notes:
- Packer templates will call the scripts in ../scripts to build and validate the ISO.
- In CI, use a privileged runner or nested virtualization for QEMU operations.

Packer example

- Use `image-builder/packer/template.json` as a starting point. Provide `ISO_URL` as an environment variable if you want to override the default Kali ISO.
- Build: `./image-builder/packer/build.sh` (requires packer on the host).

Golden snapshots

- After a tested build, snap the golden artifacts (e.g., critical scripts) into `image-builder/out/golden/` and sign them with your GPG key before using `guardian` repair in production.
- Example:
  - `gpg --armor --output image-builder/out/golden/metatron/policy.py.sig --detach-sign image-builder/out/golden/metatron/policy.py`
  - Set `METATRON_VERIFY_SIGNATURE=true` and `GPG_PUBLIC_KEY` in the guardian environment to enable verification at repair time.

CI Integration

- A GitHub Actions workflow `./github/workflows/image-build-self-hosted.yml` is included that runs on a self-hosted runner labeled `qemu`.
- The workflow runs `make snapshot`, `make build-iso`, performs a headless QEMU boot smoke test, runs QA checks (mounts the ISO and validates firstboot files and repo snapshot), and uploads the resulting ISO and SHA256 as artifacts.

Self-hosted runner requirements

- Runner must be capable of running QEMU (nested virtualization or a VM) and have enough RAM (2GB+ recommended).
- Install these packages on the runner:
  - `live-build`, `qemu-system-x86`, `squashfs-tools`, `genisoimage` (Ubuntu/Debian)
- Optional: to enable artifact signing, add `gpg` and configure repository secrets `GPG_PRIVATE_KEY` (armored) and optionally `GPG_PASSPHRASE`.
- Optional: to have the workflow verify signatures, add the `GPG_PUBLIC_KEY` secret (armored ASCII public key). When provided, the workflow will import the public key and verify the detached signature `iso.sha256.asc` against `iso.sha256`.
- Label the runner `qemu` so the workflow can target it.
