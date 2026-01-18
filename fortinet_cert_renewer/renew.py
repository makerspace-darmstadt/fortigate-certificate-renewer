import base64
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from cryptography import x509
from fortigate_api import FortiGate
from rich import print

from .settings import config


def validate_certificate(cert_file: Path) -> bool:
    """
    Validate if the certificate is missing or expires in less than 30 days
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
        if days_until_expiry < 30:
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
    ]
    for domain in config.CERTIFICATE_DOMAINS:
        command.append("-d")
        command.append(domain)

    subprocess.run(command, check=True)


def install_certificate(fortigate: FortiGate, cert_file: Path, key_file: Path) -> str:
    """
    Install the certificate on the Fortigate Firewall
    """
    with open(cert_file, "rb") as read:
        cert = base64.urlsafe_b64encode(read.read(-1)).decode()
    with open(key_file, "rb") as read:
        key = base64.urlsafe_b64encode(read.read(-1)).decode()

    # Install the new certificate on the Fortigate
    new_cert_name = f"{config.FORTIGATE_CERTIFICATE_NAME}_{datetime.today().strftime('%Y-%m-%d')}"
    print(f"Installing new certificate {new_cert_name} on Fortigate.")
    data = {
        "certname": new_cert_name,
        "file_content": cert,
        "key_file_content": key,
        "password": "",
        "scope": "global",
        "type": "regular",
    }
    # response = fortigate.post(url="api/v2/monitor/vpn-certificate/local/import", data=data)
    # if not response.ok:
    #     print("Failed to install new certificate on Fortigate. Exiting.")
    #     print(response.json())
    #     raise Exception("Failed to install new certificate on Fortigate.")

    print(f"New certificate {new_cert_name} installed on Fortigate.")
    return new_cert_name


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
    response = fortigate.put(url=f"api/v2/cmdb/user/setting?vdom={config.FORTIGATE_VDOM}", data=update_data)
    if not response.ok:
        print("Failed to update user authentication configuration on Fortigate. Exiting.")
        print(response.json())

    print(f"User authentication configuration updated to use certificate {cert_name}.")


def main() -> None:
    """
    Renew the certificate on the Fortigate Firewall. Steps are as follows:

    - Verify if the certificate is missing or expires in less than 30 days
    - Obtain a new certificate from Lets Encrypt if required
    - Install the new certificate on the Fortigate Firewall
    - Install the Intermediate CA if not already installed
    - Update the VPN configuration to use the new certificate
    - Delete the old certificate from the Fortigate Firewall
    """

    config_path = Path(config.CERTBOT_BASE_PATH) / "config" / "live" / config.CERTIFICATE_DOMAINS[0]
    cert_file = config_path / "cert.pem"
    key_file = config_path / "privkey.pem"

    # Validate if the certificate is valid
    if validate_certificate(cert_file):
        print("Certificate is valid, nothing to do.")
        # sys.exit(0)
    else:
        # Get a new certificate from Lets Encrypt
        print("Certificate is missing or expires in less than 30 days. Trying to obtain a new certificate.")
        get_certificate()

    # Connect to the Fortigate API
    fortigate = FortiGate(
        host=config.FORTIGATE_API_URL, token=config.FORTIGATE_API_TOKEN, verify=config.FORTIGATE_TLS_VERIFY
    )
    fortigate.login()

    # Try reading the current certificate from the Fortigate
    current_cert_name: str | None = None
    response = fortigate.get(url=f"api/v2/cmdb/vpn.certificate/local?vdom={config.FORTIGATE_VDOM}")
    if response.status_code != 200:
        print("Failed to read current certificate from Fortigate. Existing files will not be deleted.")
        print(response)
        return
    else:
        # Parse the response
        current_certs = response.json()
        matching_certs = [
            cert for cert in current_certs[0]["results"] if cert["name"].startswith(config.FORTIGATE_CERTIFICATE_NAME)
        ]
        if matching_certs:
            print(f"Found {len(matching_certs)} matching certificates.")
            current_cert_name = matching_certs[0]["name"]
        else:
            print("No matching certificates found.")

    # Install the new certificate on the Fortigate
    new_cert_name = install_certificate(fortigate, cert_file, key_file)

    # Update the user authentication configuration
    update_fortigate_certificate_configuration(fortigate, new_cert_name)

    # Delete the old certificate
    print(f"Current certificate name: {current_cert_name}")
    print(f"New certificate name: {new_cert_name}")
    if current_cert_name and current_cert_name != new_cert_name:
        print(f"Deleting old certificate {current_cert_name}")
        response = fortigate.delete(url=f"api/v2/cmdb/certificate/local/{current_cert_name}")
        if not response.ok:
            print("Failed to delete old certificate on Fortigate. Exiting.")
            print(response.json())
            return

    print("Certificate renewal successful.")


if __name__ == "__main__":
    main()
