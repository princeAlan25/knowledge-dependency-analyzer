from functools import lru_cache
from pathlib import Path

from pydantic import Field, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/kda/platform/config.py -> the repository root. The evaluation scripts and the API
# are two views of one checkout, which is what lets the API show exactly the artifacts a
# reviewer finds on disk. Deployments that separate them set KDA_EVALUATION_RESULTS_DIR.
_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KDA_", env_file=".env", extra="forbid")

    database_url: PostgresDsn = Field(
        default=PostgresDsn("postgresql+psycopg://kda:kda@localhost:5433/kda"),
    )

    # Where the scripts under evaluation/ write their timestamped artifacts. The API reads
    # this directory and never writes to it: results come from a seeded, recorded script run,
    # not from an HTTP request.
    evaluation_results_dir: Path = _REPOSITORY_ROOT / "evaluation" / "results"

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

    # Phase 8 asks a language model about prerequisite pairs, through OmniRoute: a
    # self-hosted, MIT-licensed gateway fronting many providers over one OpenAI-compatible
    # endpoint. Default is its local address. Any compatible endpoint works by changing this,
    # so the provider stays configuration rather than code.
    llm_base_url: str = "http://localhost:20128/v1"

    # No default model on purpose. A result has to name the model that produced it, and a
    # default here would let a run happen without anyone choosing - or recording - which.
    llm_model: str = ""

    # Empty is legitimate: OmniRoute runs locally and needs no credentials by default. A key
    # is sent only when one is set. SecretStr regardless, so a key that does exist cannot
    # reach a log line, a traceback or an evaluation artifact through an accidental repr.
    llm_api_key: SecretStr = SecretStr("")

    # Zero for what determinism is available. Sampling is not guaranteed reproducible even at
    # zero, which is exactly why the recorded answers rather than the model are what results
    # are rebuilt from. See ADR-0009.
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)

    # Generous, because the free providers behind the gateway are slow and a request that
    # times out has still spent the allowance.
    llm_timeout_seconds: float = Field(default=120.0, gt=0.0)

    # Free tiers rate-limit hard, and a sweep of a sub-domain is hundreds of calls.
    llm_max_attempts: int = Field(default=5, ge=1)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
