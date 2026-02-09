Suricata placeholder

This folder contains a minimal Suricata config to use as a starting point.
To run Suricata and capture on host interface, run (may require privileges):

# example local run
# docker compose up -d suricata
# docker exec -it dig-one-suricata suricata -c /etc/suricata/suricata.yaml -i eth0

Note: For development, `network_mode: host` is used in docker-compose. In production, tune the interface and rulesets.
