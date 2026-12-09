"""
Application wide settings read from env variables
"""

from enum import StrEnum

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class KeyAlgorithm(StrEnum):
    """
    Key algorithms for the certificate. Limited to what Let's Encrypt accepts for certificate keys
    (RSA 2048/3072/4096 and ECDSA P-256/P-384), certbot itself would also offer P-521.
    """

    ECDSA_P256 = "ecdsa-p256"
    ECDSA_P384 = "ecdsa-p384"
    RSA_2048 = "rsa-2048"
    RSA_3072 = "rsa-3072"
    RSA_4096 = "rsa-4096"

    @property
    def certbot_args(self) -> list[str]:
        """
        Certbot command line arguments selecting this key algorithm
        """
        key_type, parameter = self.value.split("-")
        if key_type == "ecdsa":
            return ["--key-type", "ecdsa", "--elliptic-curve", f"sec{parameter}r1"]
        return ["--key-type", "rsa", "--rsa-key-size", parameter]


class Settings(BaseSettings):
    """
    All Application Settings
    """

    FORTIGATE_API_URL: str = Field(default="fortigate.mksp-da.de")
    FORTIGATE_API_TOKEN: str = Field()
    # The Fortigate serves the certificate this tool installs on its admin interface, so the default
    # host name verifies. Turn it off only to recover (certificate expired, access by IP address).
    FORTIGATE_TLS_VERIFY: bool = Field(default=True)
    FORTIGATE_CERTIFICATE_NAME: str = Field(default="MKSP_LE_CERT")
    FORTIGATE_USE_VDOM: bool = Field(default=True)
    FORTIGATE_VDOM: str = Field(default="Makerspace")

    # Default Settings
    CERTBOT_BASE_PATH: str = Field(default="/app/certbot")
    CERTIFICATE_DOMAINS: list[str] = Field(
        default=["vpn.makerspace-darmstadt.de", "login.mksp-da.de", "fortigate.mksp-da.de"]
    )
    CERTIFICATE_KEY_ALGORITHM: KeyAlgorithm = Field(default=KeyAlgorithm.ECDSA_P384)
    LE_CONTACT_MAIL: str = Field(default="it@makerspace-darmstadt.de")
    REPLACE_IF_EXPIRES_IN_LESS_THAN: int = Field(default=30)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


config = Settings()  # type: ignore
