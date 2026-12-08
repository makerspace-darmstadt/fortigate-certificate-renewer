import base64
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography import x509
from fortigate_api import FortiGate

from .settings import config


def validate_certificate(cert_file: Path) -> bool:
    """
    Validate if the certificate is missing or expires in less than the configured number of days
    """

    if not cert_file.exists():
        print("Certificate files not found.")
        return False

    try:
        # Load and parse the PEM certificate
        with open(cert_file, "rb") as f:
            cert_data = f.read()
            cert = x509.load_pem_x509_certificate(cert_data)

        # Get the certificate expiry date (timezone-aware UTC datetime)
        expiry_date = cert.not_valid_after_utc
        now = datetime.now(UTC)

        # Check if certificate expires in less than 30 days
        days_until_expiry = (expiry_date - now).days
        if days_until_expiry < config.REPLACE_IF_EXPIRES_IN_LESS_THAN:
            print(f"Certificate expires in {days_until_expiry} days (less than 30 days).")
            return False

        print(f"Certificate is valid for {days_until_expiry} more days.")
        return True

    except Exception as e:
        print(f"Failed to parse certificate: {e}")
        return False


def get_certificate() -> None:
    """
    Get a certificate from Lets Encrypt
    """
    command = [
        "certbot",
        "certonly",
        "--non-interactive",
        "--agree-tos",
        "--no-eff-email",
        "--no-redirect",
        "--authenticator",
        "dns-hetzner",
        "--dns-hetzner-credentials",
        f"{config.CERTBOT_BASE_PATH}/credentials.ini",
        "--dns-hetzner-propagation-seconds",
        "60",
        "--config-dir",
        f"{config.CERTBOT_BASE_PATH}/config",
        "--work-dir",
        f"{config.CERTBOT_BASE_PATH}/work",
        "--logs-dir",
        f"{config.CERTBOT_BASE_PATH}/logs",
        "-m",
        config.LE_CONTACT_MAIL,
        # Naming the certificate explicitly is what allows certbot to change the key type (RSA <-> ECDSA)
        # of an existing certificate without asking. The name equals the one certbot picks by default.
        "--cert-name",
        config.CERTIFICATE_DOMAINS[0],
        *config.CERTIFICATE_KEY_ALGORITHM.certbot_args,
    ]
    for domain in config.CERTIFICATE_DOMAINS:
        command.append("-d")
        command.append(domain)

    subprocess.run(command, check=True)


def install_certificate(fortigate: FortiGate, cert_file: Path, key_file: Path, replace: bool) -> str:
    """
    Install the certificate on the Fortigate Firewall under the configured name.

    The name stays the same across renewals, so everything on the Fortigate that references the certificate
    (management portal, user authentication, IPsec tunnels, ...) keeps working without being touched.
    If ``replace`` is set, the certificate and key of the existing entry are replaced in place, since the
    import endpoint refuses a name that is already in use.
    """
    cert_name = config.FORTIGATE_CERTIFICATE_NAME

    if replace:
        print(f"Replacing certificate {cert_name} on Fortigate.")
        # Written twice on purpose: the IKE daemon ignores the first replacement in place of a certificate
        # that was imported, and would keep serving the previous one on IPsec tunnels. A second write of
        # the same content makes it reload (observed on FortiOS 8.0.3, the web GUI is not affected).
        for _ in range(2):
            response = fortigate.put(
                url=f"api/v2/cmdb/certificate/local/{cert_name}",
                data={"certificate": cert_file.read_text(), "private-key": key_file.read_text()},
            )
            if not response.ok:
                break
    else:
        print(f"Installing new certificate {cert_name} on Fortigate.")
        data = {
            "certname": cert_name,
            "file_content": base64.urlsafe_b64encode(cert_file.read_bytes()).decode(),
            "key_file_content": base64.urlsafe_b64encode(key_file.read_bytes()).decode(),
            "password": "",
            "scope": "global",
            "type": "regular",
        }
        response = fortigate.post(url="api/v2/monitor/vpn-certificate/local/import", data=data)

    if not response.ok:
        print("Failed to install new certificate on Fortigate. Exiting.")
        print(response.json())
        raise Exception("Failed to install new certificate on Fortigate.")

    print(f"Certificate {cert_name} installed on Fortigate.")
    return cert_name


def update_fortigate_certificate_configuration(fortigate: FortiGate, cert_name: str) -> None:
    """
    Update the Fortigate firewall to use new certificate
    - for user authentication
    - for management portal
    """

    # Update management portal certificate
    print(f"Updating management portal certificate to use certificate {cert_name}.")
    update_data = {"admin-server-cert": {"q_origin_key": cert_name}}
    response = fortigate.put(url="/api/v2/cmdb/system/global", data=update_data)
    if not response.ok:
        print("Failed to update management portal certificate on Fortigate. Exiting.")
        print(response.json())
    print(f"Management portal certificate updated to use certificate {cert_name}.")

    # Update the user authentication configuration
    print(f"Updating user authentication configuration to use certificate {cert_name}.")
    update_data = {"auth-cert": {"q_origin_key": cert_name}}

    url = "api/v2/cmdb/user/setting"
    if config.FORTIGATE_USE_VDOM:
        url += f"?vdom={config.FORTIGATE_VDOM}"

    response = fortigate.put(url=url, data=update_data)
    if not response.ok:
        print("Failed to update user authentication configuration on Fortigate. Exiting.")
        print(response.json())

    print(f"User authentication configuration updated to use certificate {cert_name}.")


def ensure_intermediate_ca(fortigate: FortiGate, existing_certs: list[dict[str, Any]], cert_file: Path) -> None:
    """
    Ensure that the intermediate CA is installed on the Fortigate Firewall,
    deletes other Lets Encrypt Intermediate CA certificates.
    """

    # Get all installed certificates (type: remote-ca)
    installed_certs = [
        {"name": c["name"], "subject": c["subject_raw"]} for c in existing_certs if c["type"] == "remote-ca"
    ]
    # Remove whitespaces and invert the order of the subject
    installed_certs = [
        {"name": c["name"], "subject": ",".join([s.strip().replace(" = ", "=") for s in c["subject"].split(",")[::-1]])}
        for c in installed_certs
    ]
    print(f"Installed certificates: {installed_certs}")

    # Get the issuer of the current certificate (read from cert file)
    with open(cert_file, "rb") as f:
        cert_data = f.read()
        cert = x509.load_pem_x509_certificate(cert_data)
    issuer = cert.issuer.rfc4514_string()
    print(f"Issuer of current certificate: {issuer}")

    if any(c["subject"] == issuer for c in installed_certs):
        print(f"Intermediate CA {issuer} already installed.")
        return

    # CA certificate is stored as chain.pem in the same directory as the cert file
    chain_file = cert_file.parent / "chain.pem"

    with open(chain_file, "rb") as read:
        chain_data = base64.urlsafe_b64encode(read.read(-1)).decode()
    data = {"file_content": chain_data, "import_method": "file", "scope": "global"}
    response = fortigate.post(url="api/v2/monitor/vpn-certificate/ca/import", data=data)
    if not response.ok:
        print("Failed to install CA certificate on Fortigate.")
        print(response.json())

    print("CA certificate installed on Fortigate.")


def main() -> None:
    """
    Renew the certificate on the Fortigate Firewall. Steps are as follows:

    - Verify if the certificate is missing or expires in less than 30 days
    - Obtain a new certificate from Lets Encrypt if required
    - Install the new certificate on the Fortigate Firewall, replacing the existing one under the same name
    - Install the Intermediate CA if not already installed
    - Update the VPN configuration to use the new certificate
    """

    # Connect to the Fortigate API
    fortigate = FortiGate(
        host=config.FORTIGATE_API_URL, token=config.FORTIGATE_API_TOKEN, verify=config.FORTIGATE_TLS_VERIFY
    )
    fortigate.login()

    # Get all available certificates to check if the current certificate is still valid
    response = fortigate.get(url="api/v2/monitor/system/available-certificates?scope=global&with_remote=1&with_ca=1")
    if response.status_code != 200:
        print("Failed to read current certificate from Fortigate, cannot continue.")
        sys.exit(1)

    all_existing_certs = response.json()["results"]

    # The certificate is installed under a fixed name and replaced in place on renewal.
    # if install_new_cert is True, the certificate will be installed (or replaced, if it already exists).
    existing_cert: dict[str, Any] | None = next(
        (
            cert
            for cert in all_existing_certs
            if cert["type"] == "local-cer" and cert["name"] == config.FORTIGATE_CERTIFICATE_NAME
        ),
        None,
    )
    install_new_cert: bool = True
    if existing_cert:
        print(f"Existing certificate found: {existing_cert['name']}")
        # valid_to contains the expiry date in linux format (1776515891). Check if it expires in less than 30 days.
        install_new_cert = (
            existing_cert["valid_to"]
            < datetime.now(UTC).timestamp() + config.REPLACE_IF_EXPIRES_IN_LESS_THAN * 24 * 60 * 60
        )
        print(f"Will need to install a new certificate: {install_new_cert} (valid_to: {existing_cert['valid_to']})")

    config_path = Path(config.CERTBOT_BASE_PATH) / "config" / "live" / config.CERTIFICATE_DOMAINS[0]
    cert_file = config_path / "cert.pem"
    key_file = config_path / "privkey.pem"

    # Validate if the certificate is valid
    if validate_certificate(cert_file):
        print("Certificate is valid, no need to request new one.")
    else:
        # Get a new certificate from Lets Encrypt
        print("Certificate is missing or expires in less than 30 days. Trying to obtain a new certificate.")
        get_certificate()

    # Install the new certificate on the Fortigate
    if install_new_cert:
        install_certificate(fortigate, cert_file, key_file, replace=existing_cert is not None)

    # Update the user authentication configuration
    update_fortigate_certificate_configuration(fortigate, config.FORTIGATE_CERTIFICATE_NAME)

    # Ensure that the intermediate CA is installed
    ensure_intermediate_ca(fortigate, all_existing_certs, cert_file)

    print("Certificate renewal successful.")


if __name__ == "__main__":
    main()
