# Fortigate Certificate Renewer

This image is intended for use as a Kubernetes Job, running periodically to refresh the VPN certificate on the Fortigate Firewall.

The script obtains a TLS certificate from Let's Encrypt using DNS-01 validation (via Hetzner DNS), installs it on the Fortigate and makes the management portal and user authentication use it. Using this approach avoids having to run Let's Encrypt natively on the firewall: native Let's Encrypt on Fortigate requires port 443 to be dedicated on the outside interface for HTTP-01 validation, which blocks hosting anything else (e.g. a Virtual IP or other HTTPS service) on that interface. Running renewal off-box with DNS-01 keeps 443 available for your own services.

## What a run does

1. Reads the certificate named `FORTIGATE_CERTIFICATE_NAME` from the Fortigate and checks whether it is missing or expires within `REPLACE_IF_EXPIRES_IN_LESS_THAN` days.
2. Checks the certificate Certbot keeps in `CERTBOT_BASE_PATH` the same way and requests a new one from Let's Encrypt if needed.
3. Installs the certificate on the Fortigate if step 1 found it missing or due: imported if the name does not exist yet, replaced in place otherwise.
4. Sets the certificate for the management portal (`admin-server-cert`) and user authentication (`auth-cert`).
5. Imports the issuing CA from Certbot's `chain.pem` if the Fortigate does not have it yet.

A run with nothing due changes nothing on the Fortigate. `CERTBOT_BASE_PATH` should be on a persistent volume, otherwise every run that installs a certificate requests a new one.

## Configuration

The following environment variables are supported:

| Environment | Required | Description | Default |
| ----------- | -------- | ----------- | ------- |
| HETZNER_DNS_API_KEY | Yes | Hetzner DNS API token; written to Certbot credentials file by entrypoint | — |
| FORTIGATE_API_TOKEN | Yes | API token to access the Fortigate firewall | — |
| FORTIGATE_API_URL | No | Fortigate host (URL without protocol) | fortigate.mksp-da.de |
| FORTIGATE_TLS_VERIFY | No | Whether to verify the Fortigate TLS certificate | true |
| FORTIGATE_CERTIFICATE_NAME | No | Name of the certificate in Fortigate | MKSP_LE_CERT |
| FORTIGATE_USE_VDOM | No | Whether the user authentication setting lives in a VDOM | true |
| FORTIGATE_VDOM | No | VDOM that contains the user authentication setting | Makerspace |
| CERTBOT_BASE_PATH | No | Writable directory for Certbot config/work/logs | /app/certbot |
| CERTIFICATE_DOMAINS | No | Domains for the certificate as a JSON list, e.g. `["vpn.example.org","login.example.org"]`. The first one names the certificate in Certbot | `["vpn.makerspace-darmstadt.de","login.mksp-da.de","fortigate.mksp-da.de"]` |
| CERTIFICATE_KEY_ALGORITHM | No | Key algorithm of the certificate: `ecdsa-p256`, `ecdsa-p384`, `rsa-2048`, `rsa-3072` or `rsa-4096` | ecdsa-p384 |
| LE_CONTACT_MAIL | No | Contact email for Let's Encrypt | it@makerspace-darmstadt.de |
| REPLACE_IF_EXPIRES_IN_LESS_THAN | No | Replace certificate if it expires within this many days | 30 |

**Hetzner DNS (DNS-01):** Certbot uses the `dns-hetzner` plugin. The container entrypoint writes `HETZNER_DNS_API_KEY` into `{CERTBOT_BASE_PATH}/credentials.ini` for Certbot.

**TLS verification:** The Fortigate API is called with certificate verification. This works because the admin interface serves the certificate this tool installs, so `FORTIGATE_API_URL` must be a host name from `CERTIFICATE_DOMAINS` (not an IP address) and the Fortigate must use the certificate for its admin interface. Set `FORTIGATE_TLS_VERIFY=false` for a run if the installed certificate has already expired or the Fortigate still serves another one; otherwise the tool cannot connect to replace it.

**Key algorithm:** The choices are the certificate key types Let's Encrypt accepts. A change of `CERTIFICATE_KEY_ALGORITHM` does not replace the current certificate, it applies from the next renewal on.

## Certificate name

The certificate is installed as `FORTIGATE_CERTIFICATE_NAME` and replaced in place on every renewal. The script itself only sets it for the management portal and user authentication. Anything else that should use it, e.g. an IPsec tunnel, is pointed at that name once by hand and then follows every renewal without further changes; the Fortigate serves a replaced certificate on IPsec within about ten seconds.

Note that existing VPN connections will be dropped when the active TLS certificate is changed.

### Upgrading from a version before 0.5.0

From 0.5.0 on the Fortigate TLS certificate is verified by default. If `FORTIGATE_API_URL` is set to an IP address, change it to a host name from `CERTIFICATE_DOMAINS` (or set `FORTIGATE_TLS_VERIFY=false`), otherwise the run fails at login.

### Upgrading from a version before 0.4.0

Earlier versions installed each renewal under a new name with a date suffix (`MKSP_LE_CERT_2026-06-03`) and deleted the previous one. From 0.4.0 on, dated certificates are ignored:

1. The first run installs the certificate under the fixed name and switches the management portal and user authentication to it.
2. Switch anything else that references the dated certificate to the fixed name (System > Certificates shows the references).
3. Delete the dated certificate by hand.

## Development

Tasks are defined in `Taskfile.yml` ([Task](https://taskfile.dev)) and use Poetry:

| Command | Purpose |
| ------- | ------- |
| `task install` | Install the dependencies |
| `task lint` | Run ruff and mypy |
| `task run` | Run the script locally, configured through `.env` (see `.env.example`) |
| `task build` / `task run-docker` | Build and run the container image locally |
| `task release VERSION=x.y.z` | Set the version, commit, tag and push; the tag pipeline builds and pushes the image |
