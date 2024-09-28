# Fortigate Certificate Renewer

This image is intended to use as Kubernetes Job, running periodically to refresh the VPN certificate on the Fortigate Firewall

The following environment variables are supported:

| Environment    | Required | Description | Default |
| -------- | ------- | --- | --- |
| HETZNER_DNS_API_KEY | Yes | Hetzner DNS Token used to create record for DNS-01 validation | None |
| FORTIGATE_API_TOKEN | Yes | API Token to access Fortigate Firewall | None |
| FORTIGATE_API_URL | No | URL without protocol used to connect to FortiGate | fortigate.mksp-da.de |
| FORTIGATE_TLS_VERIFY | No | Whether to validate TLS certificate or not | False |
| FORTIGATE_CERTIFICATE_NAME | No | Name of the certificate file to be used in FortiGate | makerspace_vpn |
| FORTIGATE_VDOM | No | VDOM containing VPN settings + cert | Makerspace |
| CERTBOT_BASE_PATH | No | Directory to be used with Certbot - must be writable by container user | /app/certbot |
| RENEWAL_DOMAIN  | No    | Domain to be used in certificate | "vpn.makerspace-darmstadt.de" |
| LE_CONTACT_MAIL | No   | Contact Mail for Lets Encrypt  | "it@makerspace-darmstadt.de" |

Note that existing VPN connections will be dropped when changing the active TLS certificate.