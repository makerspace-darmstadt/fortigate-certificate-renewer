import base64
from datetime import datetime
from pathlib import Path

from fortigate_api import FortiGate

from .settings import config


def main():
    # This is the main function that should be called when the script is executed

    # Check if the certificate file exists
    config_path = Path(config.CERTBOT_BASE_PATH) / "config" / "live" / config.RENEWAL_DOMAIN
    cert_file = config_path / "cert.pem"
    key_file = config_path / "privkey.pem"

    if not cert_file.exists() or not key_file.exists():
        print("Certificate files not found. Exiting.")
        return

    # Connect to the Fortigate API
    fortigate = FortiGate(
        host=config.FORTIGATE_API_URL,
        token=config.FORTIGATE_API_TOKEN,
        verify=config.FORTIGATE_TLS_VERIFY,
    )
    fortigate.login()

    # Read the certificate files
    with open(cert_file, "rb") as read:
        cert = base64.urlsafe_b64encode(read.read(-1)).decode()
    with open(key_file, "rb") as read:
        key = base64.urlsafe_b64encode(read.read(-1)).decode()

    if not cert or not key:
        print("Failed to read certificate files. Exiting.")
        return

    # Try reading the current certificate from the Fortigate
    response = fortigate.get(url=f"api/v2/cmdb/vpn.certificate/local?vdom={config.FORTIGATE_VDOM}")
    if response.status_code != 200:
        print("Failed to read current certificate from Fortigate. Existing files will not be deleted.")
        print(response)
        return
    else:
        # Parse the response
        current_certs = response.json()
        current_cert_name: str | None = next(
            (
                cert["name"]
                for cert in current_certs[0]["results"]
                if cert["name"].startswith(config.FORTIGATE_CERTIFICATE_NAME)
            ),
            None,
        )

    # Install the new certificate on the Fortigate
    new_cert_name = f"{config.FORTIGATE_CERTIFICATE_NAME}_{datetime.today().strftime('%Y-%m-%d')}"
    data = {
        "certname": new_cert_name,
        "file_content": cert,
        "key_file_content": key,
        "password": "",
        "scope": "vdom",
        "vdom": config.FORTIGATE_VDOM,
        "type": "regular",
    }
    response = fortigate.post(url="api/v2/monitor/vpn-certificate/local/import", data=data)
    if not response.ok:
        print("Failed to install new certificate on Fortigate. Exiting.")
        print(response.json())
        return

    # Update the VPN configuration
    update_data = {"servercert": {"q_origin_key": new_cert_name}}
    response = fortigate.put(url=f"api/v2/cmdb/vpn.ssl/settings?vdom={config.FORTIGATE_VDOM}", data=update_data)
    if not response.ok:
        print("Failed to update VPN configuration on Fortigate. Exiting.")
        print(response.json())
        return

    # Delete the old certificate
    if current_cert_name:
        print(f"Deleting old certificate {current_cert_name}")
        response = fortigate.delete(
            url=f"api/v2/cmdb/vpn.certificate/local/{current_cert_name}?vdom={config.FORTIGATE_VDOM}"
        )
        if not response.ok:
            print("Failed to delete old certificate on Fortigate. Exiting.")
            print(response.json())
            return

    print("Certificate renewal successful.")


if __name__ == "__main__":
    main()
