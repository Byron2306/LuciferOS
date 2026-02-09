LUKS + gocryptfs guidance for LuciferOS installer

This document explains how to set up LUKS full-disk encryption and gocryptfs for secrets when installing on a target machine.

High-level options

1. LUKS full-disk during installation
   - During the Debian/Kali installer, choose manual partitioning and configure an encrypted LVM or LUKS root.
   - Follow Kali/Debian docs for encrypting root and creating a separate unencrypted /boot partition.
   - After installation, configure `/etc/crypttab` and `update-initramfs -u` as usual.

2. LUKS after installation (less common)
   - Create a LUKS partition and copy data into it. This is advanced and risky; ensure good backups.

3. gocryptfs for the repository secrets
   - Use `gocryptfs` to keep `./secrets` encrypted on-disk while providing a plaintext mount point when needed.
   - Use the provided `scripts/setup_encrypted_secrets.sh` helper to initialize and mount the secrets store non-interactively (support for `--password-env`).

Firstboot integration

- The image builder's firstboot script can run `deploy/provision_kali.sh` which supports `--init-secrets` to initialize an encrypted secrets store using `gocryptfs` and write the automated password to `/etc/default/dig-one` (secure mode 600).
- This approach keeps secrets encrypted at rest while enabling automated provisioning in controlled environments.

Security notes

- Keep the `SECRETS_PASSWORD` in a protected place (e.g., an alternative secret store or a hardware security module) and rotate regularly.
- For production, consider integrating with a Vault server instead of storing the password in `/etc/default`.
- Test recovery procedures and ensure backups exist before enabling full-disk encryption on critical systems.
