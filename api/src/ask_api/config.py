"""config: config.yaml -> Config."""

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

# api/config.yaml; ASK_API_CONFIG overrides it
DEFAULT_PATH = Path(__file__).resolve().parents[2] / 'config.yaml'


@dataclass(frozen=True)
class Llm:
    model: str
    reasoning: str
    max_output_tokens: int
    price_input: float           # USD per 1M tokens
    price_cached: float
    price_cache_write: float
    price_output: float

    def cost(self, input_tokens: int, cached: int, cache_write: int, output_tokens: int) -> float:
        fresh = input_tokens - cached - cache_write
        return (fresh * self.price_input + cached * self.price_cached
                + cache_write * self.price_cache_write + output_tokens * self.price_output) / 1_000_000


@dataclass(frozen=True)
class Guard:
    moderation_model: str
    triage_max_output_tokens: int


@dataclass(frozen=True)
class Limits:
    question_chars: int
    questions_per_session: int
    session_ttl_minutes: int     # idle time
    history_pairs: int           # question-answer pairs sent to the model
    ip_questions_per_hour: int
    guard_strikes: int           # attacks before the session is closed
    daily_budget_usd: float      # whole site, per UTC day


@dataclass(frozen=True)
class Config:
    knowledge: Path              # not in git
    models: Path
    embedding_model: str
    collection: str
    search_sections: int         # sections sent to the model
    min_score: float
    llm: Llm
    guard: Guard
    limits: Limits
    journal_days: int
    monthly_limit_usd: float     # set in the OpenAI project, shown in the admin


def load_config(path: Path | None = None) -> Config:
    path = path or Path(os.environ.get('ASK_API_CONFIG', DEFAULT_PATH))
    with path.open(encoding='utf-8') as f:
        raw = yaml.safe_load(f)
    return Config(
        knowledge=(path.parent / raw['knowledge']).resolve(),
        models=(path.parent / raw['models']).resolve(),
        embedding_model=raw['embedding']['model'],
        collection=raw['qdrant']['collection'],
        search_sections=raw['search']['sections'],
        min_score=raw['search']['min_score'],
        llm=Llm(**raw['llm']),
        guard=Guard(**raw['guard']),
        limits=Limits(**raw['limits']),
        journal_days=raw['journal']['retention_days'],
        monthly_limit_usd=raw['admin']['openai_monthly_limit_usd'],
    )
