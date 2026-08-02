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

    # The posterior at or above which a component counts as mastered, and therefore the
    # point at which the backward walk stops looking further back. 0.95 is Corbett and
    # Anderson's mastery criterion from the original knowledge-tracing work, used in the ACT
    # Programming Tutor. Single-sourced here rather than written into the tracer, because it
    # is the parameter most likely to be questioned and most likely to be varied. See
    # ADR-0007.
    mastery_threshold: float = Field(default=0.95, ge=0.0, le=1.0)

    # A verdict resting on parameters below this discriminability is reported as weak. The
    # walk is not changed by it. 0.6 is the edge of the guess <= 0.30, slip <= 0.10 region the
    # BKT literature treats as interpretable, not a value tuned to any result here. See
    # ADR-0008 and the constant in features/backward_tracing/tracer.py.
    weak_discriminability: float = Field(default=0.6, ge=0.0, le=1.0)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
