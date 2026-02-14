"""
Application wide settings read from env variables
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All Application Settings
    """

    FORTIGATE_API_URL: str = Field(default="fortigate.mksp-da.de")
    FORTIGATE_API_TOKEN: str = Field()
    FORTIGATE_TLS_VERIFY: bool = Field(default=False)
    FORTIGATE_CERTIFICATE_NAME: str = Field(default="MKSP_LE_CERT")
    FORTIGATE_USE_VDOM: bool = Field(default=True)
    FORTIGATE_VDOM: str = Field(default="Makerspace")

    # Default Settings
    CERTBOT_BASE_PATH: str = Field(default="/app/certbot")
    CERTIFICATE_DOMAINS: list[str] = Field(
        default=["vpn.makerspace-darmstadt.de", "login.mksp-da.de", "fortigate.mksp-da.de"]
    )
    LE_CONTACT_MAIL: str = Field(default="it@makerspace-darmstadt.de")
    REPLACE_IF_EXPIRES_IN_LESS_THAN: int = Field(default=30)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


config = Settings()  # type: ignore
