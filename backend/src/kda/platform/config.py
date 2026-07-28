from functools import lru_cache

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KDA_", env_file=".env", extra="forbid")

    database_url: PostgresDsn = Field(
        default=PostgresDsn("postgresql+psycopg://kda:kda@localhost:5433/kda"),
    )

    # Every stochastic step in the project draws from this, so an evaluation run can be
    # reproduced exactly from the value recorded in its result artifact.
    random_seed: int = 20260801


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
