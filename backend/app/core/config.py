from decimal import Decimal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Café & F&B POS"
    VERSION: str = "2.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # The application signs in as a role that owns no table and cannot switch row-level security off (SEC-31).
    DATABASE_URL: str = "postgresql+asyncpg://fbpos_app@localhost:5432/cfms_saas"
    # Workspaces, provisioning and platform users only. Empty = the same as DATABASE_URL (SQLite in tests).
    CONTROL_DATABASE_URL: str = ""
    # The owner of the tables, for migrations. The running server never uses it.
    SYNC_DATABASE_URL: str = "postgresql+psycopg2://cfms@localhost:5432/cfms_saas"

    # Every company has its own address: <workspace>.BASE_DOMAIN. Browsers send *.localhost to this computer by themselves.
    BASE_DOMAIN: str = "localhost"
    # The operator's own address. It never opens a company, and company addresses never open the platform console.
    PLATFORM_HOST: str = "platform.localhost"
    # shared = many companies, found by address. dedicated = one company on its own server, at any address.
    DEPLOYMENT_MODE: str = "shared"
    # The code of that one company when DEPLOYMENT_MODE=dedicated.
    DEDICATED_WORKSPACE: str = ""
    TRIAL_DAYS: int = 14
    # ── What companies pay the operator (M19) ──
    # Printed on every invoice. Companies' own details are records of the company and never stand here.
    OPERATOR_NAME: str = ""
    OPERATOR_ADDRESS: str = ""
    OPERATOR_TAX_ID: str = ""
    # How to pay: bank, account name and number. Printed on the invoice and shown on the page where a company pays.
    PAYMENT_INSTRUCTIONS: str = ""
    # 0.10 = 10%, the example of the SRS. A licensed tax adviser confirms the treatment before the first real invoice.
    SUBSCRIPTION_TAX_RATE: Decimal = Field(Decimal("0.10"), ge=0, le=1)
    INVOICE_DUE_DAYS: int = Field(7, ge=0, le=60)
    # Signs the confirmations of the provider that collects subscriptions. Never the one of the tills. Empty = none is connected.
    SUBSCRIPTION_WEBHOOK_SECRET: str = ""
    # The longest support access a company can approve (BR-PAD-02). Never more than 4 hours.
    SUPPORT_GRANT_MAX_HOURS: int = Field(4, ge=1, le=4)
    # A folder that nginx shows at /status, so the page also works while this server does not. Empty = no page.
    STATUS_DIR: str = ""
    # Development without nginx only: the pages of `pnpm dev` reach the API through a proxy that changes the Host header
    TRUST_FORWARDED_HOST: bool = False
    # true = also create the demonstration company. Refused on a shared production server (BR-TEN-02).
    DEMO_DATA: bool = False

    # Signs every sign-in. ops/setup.ps1 makes a random one; the server does not start with one that was published.
    JWT_SECRET_KEY: str = ""
    # Signs platform sign-ins, always with another key than companies (SEC-36). Empty = the platform console is closed.
    PLATFORM_JWT_SECRET_KEY: str = ""
    PLATFORM_TOKEN_MINUTES: int = 60
    # true = development, tests and demos only: the published demo password and a weak JWT_SECRET_KEY are accepted.
    ALLOW_DEMO_LOGINS: bool = False
    # true = testing only: buttons that sign in without a password, on the computer that runs the system and nowhere else.
    QUICK_LOGIN: bool = False
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    MAX_FAILED_LOGIN_ATTEMPTS: int = 10
    LOCKOUT_MINUTES: int = 15

    DEFAULT_ZONE: str = "Asia/Phnom_Penh"
    TRADING_CUTOFF: str = "04:00"
    STATION_ACK_SECONDS: int = 30
    PENDING_TENDER_MINUTES: int = 5
    DEFAULT_USD_TO_KHR: float = 4000.0
    CASHIER_DISCOUNT_CEILING_USD: float = 1.00

    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_PUBLIC_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin123"
    MINIO_BUCKET: str = "cfms-artifacts"
    MINIO_SECURE: bool = False
    LOCAL_STORAGE_DIR: str = "./storage_artifacts"
    BACKUP_DIR: str = "/backups"

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080,http://127.0.0.1:3000,http://127.0.0.1:8080"

    # Shared secret of the payment provider's signed confirmations; empty means no provider is connected.
    PAYMENT_WEBHOOK_SECRET: str = ""
    # Lets staff press "Simulate provider confirmation" for demos and training. Never enable at a trading outlet.
    PAYMENT_TEST_MODE: bool = False

    # false = no Telegram, webhook, SMS or email leaves this system. Use it for restore drills and test copies (SEC-30).
    MESSAGING_ENABLED: bool = True
    # Encrypts the saved bot token, SMTP password and so on; empty = derived from JWT_SECRET_KEY.
    MESSAGING_SECRET_KEY: str = ""

    @model_validator(mode="after")
    def _needs_own_secret(self):
        published = ("cfms-bmc-enterprise-jwt-secret-key", "replace-with-")
        if not self.ALLOW_DEMO_LOGINS and (len(self.JWT_SECRET_KEY) < 32 or self.JWT_SECRET_KEY.startswith(published)):
            raise ValueError("JWT_SECRET_KEY must be your own random text of 32 characters or more. Run ops/setup.ps1, or set ALLOW_DEMO_LOGINS=true for development.")
        self.JWT_SECRET_KEY = self.JWT_SECRET_KEY or "development-only-key-never-used-by-a-real-system"
        if self.PLATFORM_JWT_SECRET_KEY and (len(self.PLATFORM_JWT_SECRET_KEY) < 32 or self.PLATFORM_JWT_SECRET_KEY == self.JWT_SECRET_KEY):
            raise ValueError("PLATFORM_JWT_SECRET_KEY must be 32 characters or more and differ from JWT_SECRET_KEY (SEC-36).")
        if self.DEPLOYMENT_MODE not in ("shared", "dedicated"):
            raise ValueError("DEPLOYMENT_MODE must be shared or dedicated.")
        if self.DEPLOYMENT_MODE == "dedicated" and not self.DEDICATED_WORKSPACE:
            raise ValueError("DEPLOYMENT_MODE=dedicated needs DEDICATED_WORKSPACE, the code of the company.")
        if self.DEMO_DATA and self.DEPLOYMENT_MODE == "shared" and not (self.ALLOW_DEMO_LOGINS or self.QUICK_LOGIN):
            raise ValueError("DEMO_DATA=true is refused on a shared production server (BR-TEN-02). It needs ALLOW_DEMO_LOGINS or QUICK_LOGIN, which are for testing.")
        self.BASE_DOMAIN, self.PLATFORM_HOST = self.BASE_DOMAIN.strip().lower().strip("."), self.PLATFORM_HOST.strip().lower().strip(".")
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
