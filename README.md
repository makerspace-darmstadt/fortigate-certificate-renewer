# Fortigate Certificate Renewer

This image is intended for use as a Kubernetes Job, running periodically to refresh the VPN certificate on the Fortigate Firewall.

The script obtains a TLS certificate from Let's Encrypt using DNS-01 validation (via Hetzner DNS), installs it on the Fortigate, updates the VPN and management portal to use it, and optionally manages the intermediate CA. Using this approach avoids having to run Let's Encrypt natively on the firewall: native Let's Encrypt on Fortigate requires port 443 to be dedicated on the outside interface for HTTP-01 validation, which blocks hosting anything else (e.g. a Virtual IP or other HTTPS service) on that interface. Running renewal off-box with DNS-01 keeps 443 available for your own services.

The following environment variables are supported:

| Environment | Required | Description | Default |
| ----------- | -------- | ----------- | ------- |
| HETZNER_DNS_API_KEY | Yes | Hetzner DNS API token; written to Certbot credentials file by entrypoint | — |
| FORTIGATE_API_TOKEN | Yes | API token to access the Fortigate firewall | — |
| FORTIGATE_API_URL | No | Fortigate host (URL without protocol) | fortigate.mksp-da.de |
| FORTIGATE_TLS_VERIFY | No | Whether to verify the Fortigate TLS certificate | false |
| FORTIGATE_CERTIFICATE_NAME | No | Name of the certificate in Fortigate | MKSP_LE_CERT |
| FORTIGATE_USE_VDOM | No | Whether to use a VDOM for VPN/cert config | true |
| FORTIGATE_VDOM | No | VDOM that contains VPN settings and certificate | Makerspace |
| CERTBOT_BASE_PATH | No | Writable directory for Certbot config/work/logs | /app/certbot |
| CERTIFICATE_DOMAINS | No | Comma-separated list of domains for the certificate | vpn.makerspace-darmstadt.de, login.mksp-da.de, fortigate.mksp-da.de |
| CERTIFICATE_KEY_ALGORITHM | No | Key algorithm of the certificate: `ecdsa-p256`, `ecdsa-p384`, `rsa-2048`, `rsa-3072` or `rsa-4096` | ecdsa-p384 |
| LE_CONTACT_MAIL | No | Contact email for Let's Encrypt | it@makerspace-darmstadt.de |
| REPLACE_IF_EXPIRES_IN_LESS_THAN | No | Replace certificate if it expires within this many days | 30 |

**Hetzner DNS (DNS-01):** Certbot uses the `dns-hetzner` plugin. The container entrypoint writes `HETZNER_DNS_API_KEY` into `{CERTBOT_BASE_PATH}/credentials.ini` for Certbot.

**Key algorithm:** The choices are the certificate key types Let's Encrypt accepts. A change of `CERTIFICATE_KEY_ALGORITHM` does not replace the current certificate, it applies from the next renewal on.

**Certificate name:** The certificate is installed as `FORTIGATE_CERTIFICATE_NAME` and replaced in place on every renewal, so whatever references it on the Fortigate (management portal, user authentication, IPsec tunnels) needs no change. Anything else that should use the certificate (e.g. an IPsec tunnel) is pointed at that name once, by hand.

**Upgrading from a version with dated names:** Earlier versions installed each renewal under a new name with a date suffix (`MKSP_LE_CERT_2026-06-03`). The first run of this version installs the certificate under the fixed name and switches the management portal and user authentication to it. The dated certificate is left alone: switch anything else that references it to the fixed name, then delete it by hand.

Note that existing VPN connections will be dropped when the active TLS certificate is changed.
