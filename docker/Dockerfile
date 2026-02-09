FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends tor curl netcat-openbsd openssh-client && \
    rm -rf /var/lib/apt/lists/*

# Install cosign (for runtime signature verification), syft (SBOM), and trivy (vuln scanning)
RUN curl -sfL https://github.com/sigstore/cosign/releases/latest/download/cosign-linux-amd64 -o /usr/local/bin/cosign && chmod +x /usr/local/bin/cosign \
 && curl -sfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin v0.80.0 || true \
 && curl -sfL https://github.com/aquasecurity/trivy/releases/latest/download/trivy_0.44.2_Linux-64bit.tar.gz | tar zx -C /usr/local/bin trivy || true

WORKDIR /opt/app

COPY app/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts /opt/app/scripts
RUN chmod +x /opt/app/scripts/*.sh || true
COPY tor/torrc /etc/tor/torrc
COPY metatron/seccomp/profile.json /run/secrets/seccomp_profile.json
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# create a non-root user for running the application
RUN adduser --disabled-password --gecos '' app || true
RUN mkdir -p /var/lib/tor || true
RUN chown -R app:app /opt/app || true
RUN chown -R debian-tor:debian-tor /var/lib/tor 2>/dev/null || true
RUN mkdir -p /var/lib/tor/hidden_service || true
RUN chown -R debian-tor:debian-tor /var/lib/tor/hidden_service 2>/dev/null || true
RUN mkdir -p /run/secrets || true
RUN chown -R app:app /run/secrets || true
RUN mkdir -p /var/log || true
RUN touch /var/log/bridge.log || true
RUN chown -R app:app /var/log/bridge.log || true
RUN mkdir -p /var/log && touch /var/log/bridge_calls.log || true
RUN chown -R app:app /var/log/bridge_calls.log || true

ENV HTTP_PROXY=socks5h://127.0.0.1:9050 HTTPS_PROXY=socks5h://127.0.0.1:9050

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://127.0.0.1:5000/ || exit 1

CMD ["/entrypoint.sh"]
