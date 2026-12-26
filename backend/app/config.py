"""All runtime settings, read from environment variables (or a local .env file)."""

from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

IST = ZoneInfo("Asia/Kolkata")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dellivery.db"

    # TMS sandbox
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""  # default tenant the worker polls; empty = no polling
    tms_rate_per_min: int = 30  # per key, per process. Split it when web + worker share a key.
    tms_max_attempts: int = 5
    tms_timeout_s: float = 10.0

    # LLM: "rules" (no external call), "anthropic" or "openrouter" (open-weights models). Rules always read first;
    # the LLM reads unclear turns and words replies. Without the provider's API key it runs on rules alone.
    llm_provider: str = "anthropic"
    anthropic_api_key: str = ""
    llm_model: str = "claude-haiku-5-5"
    # Leave unset: the price follows LLM_MODEL (llm.CLAUDE_USD_PER_MTOK). Set both only for a model not in that table.
    llm_usd_per_mtok_in: float | None = None
    llm_usd_per_mtok_out: float | None = None
    openrouter_api_key: str = ""
    openrouter_model: str = "qwen/qwen3-235b-a22b-2507"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # "llm": the LLM rewords each reply, checked before sending (phrasing.py); needs an LLM provider.
    # "template": the fixed template text only.
    reply_mode: str = "llm"
    # Per-language reply model, an OpenRouter model id per language, e.g. REPLY_MODELS='{"ta": "sarvamai/sarvam-m"}'.
    # Languages not listed use the main LLM. Needs OPENROUTER_API_KEY; works with either LLM_PROVIDER.
    reply_models: dict[str, str] = {}
    usd_to_inr: float = 92.85  # ECB reference rate 2026-12-23 (frankfurter.dev). Set USD_TO_INR to your card's rate.

    # Behaviour
    eval_hooks_enabled: bool = False
    app_env: str = "dev"  # dev | prod
    railway_environment_name: str = ""  # set by Railway itself: any Railway deploy counts as prod
    reminder_after_min: float = 30.0
    handoff_after_min: float = 60.0  # after the reminder
    poll_interval_s: int = 300
    poll_ndrs: bool = True  # false locally: no bulk import of the seeded NDRs; "Simulate NDR" still works
    worker_tick_s: int = 10
    run_worker_in_api: bool = False  # single-service deploys: run the worker loop inside the API process
    ops_contact: str = "1800-419-0000"
    # "phone": STOP blocks every shipment of that customer (legal default).
    # "shipment": only that shipment. Use for the sandbox, where all test NDRs share one phone number.
    opt_out_scope: str = "phone"
    # The TMS sandbox gives every NDR the brand Wakefit. True: swap in a configured brand (brand_settings, by AWB) on poll and
    # "Simulate NDR", so the desk shows per-brand behaviour. Never set this against a real TMS.
    sandbox_random_brands: bool = False

    # Ops console auth
    ops_users: str = "ops:ops123,lead:lead123"  # user:password pairs
    session_secret: str = "dev-only-change-me"
    cookie_secure: bool = False

    log_level: str = "INFO"
    log_json: bool = True

    @property
    def dev_tools(self) -> bool:
        """Local-only tools (transcript export, which hands out raw customer messages). Off in prod."""
        return self.app_env != "prod" and not self.railway_environment_name


@lru_cache
def get_settings() -> Settings:
    return Settings()


def now_ist() -> datetime:
    return datetime.now(IST)
