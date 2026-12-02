"""Runtime configuration, loaded once from the environment and `.env`.

The CoinGecko key is never logged, printed or serialised. It lives in a
`SecretStr` so an accidental `repr()` or log line shows `**********`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def find_repo_root(start: Path | None = None) -> Path:
    """Walk up from the start directory to the repository root."""
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "package.json").is_file():
            return candidate
    return current


def _env_file() -> Path | None:
    for candidate in (Path.cwd().resolve(), *Path.cwd().resolve().parents):
        path = candidate / ".env"
        if path.is_file():
            return path
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    coingecko_api_key: SecretStr | None = None
    coingecko_base_url: str = "https://pro-api.coingecko.com/api/v3"
    coingecko_ws_url: str = "wss://stream.coingecko.com/v1"
    coingecko_budget_soft: int = 200_000
    coingecko_budget_hard: int = 350_000
    coingecko_max_rpm: int = 400
    coingecko_max_concurrency: int = 5

    db_path: Path = Path("data/strategy-lab.sqlite")
    cache_dir: Path = Path(".cache")

    api_port: int = 8000
    web_origin: str = "http://localhost:3000"

    session_secret: SecretStr | None = None
    siws_domain: str = "localhost:3000"
    solana_rpc_url: str = "https://api.devnet.solana.com"
    solana_network: str = Field(default="devnet", pattern="^(devnet|mainnet-beta)$")

    @property
    def has_api_key(self) -> bool:
        return self.coingecko_api_key is not None and bool(
            self.coingecko_api_key.get_secret_value().strip()
        )

    @property
    def db_file(self) -> Path:
        return self.db_path if self.db_path.is_absolute() else find_repo_root() / self.db_path

    @property
    def cache_path(self) -> Path:
        return self.cache_dir if self.cache_dir.is_absolute() else find_repo_root() / self.cache_dir

    def require_api_key(self) -> str:
        if not self.has_api_key:
            raise MissingApiKey(
                "COINGECKO_API_KEY is not set. Copy .env.example to .env and add your key, "
                "or run against recorded fixtures with --offline."
            )
        assert self.coingecko_api_key is not None
        return self.coingecko_api_key.get_secret_value().strip()


class MissingApiKey(RuntimeError):
    """Raised when a live call is attempted without a configured key."""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
