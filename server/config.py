import logging
import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)
from ruamel.yaml import YAML, YAMLError

log = logging.getLogger(__name__)


class ConfigError(Exception):
    pass


ModelMode = Literal["vendor", "local_first", "local_only"]
Category = Literal["classification", "extraction", "chat", "reasoning", "grading"]
CATEGORIES: tuple[str, ...] = ("classification", "extraction", "chat", "reasoning", "grading")
# Each job asks for a category, not a model: config.yaml picks one model per category.
JOB_CATEGORY: dict[str, Category] = {
    "chat": "chat",
    "loops": "reasoning",
    "eval_judge": "grading",
    "nightly_extraction": "extraction",
    "page_summary": "extraction",
    "category_suggestions": "classification",
}
RENAMED_MODELS = {
    "default": "models.default is now models.chat",
    "small": "models.small is now models.extraction and models.classification",
    "grader": "models.grader is now models.grading",
}
# OpenRouter's documented way to turn thinking off is effort "none"; "off" reads better in YAML.
Effort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]


@dataclass(frozen=True)
class ModelChoice:
    """What the owner picked for one chat; None means the configured default."""

    model: str | None
    effort: str | None


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["openai", "openrouter", "ollama"]
    model: str
    base_url: str | None = None
    zdr: bool = False  # OpenRouter only: route to zero-data-retention providers
    only: list[str] = []  # OpenRouter only: allowed provider slugs, e.g. ["amazon-bedrock"]
    fallbacks: list[str] = []  # OpenRouter only: backup model ids, tried in order
    cache: bool = False  # mark the system prompt for prompt caching (Anthropic via OpenRouter)
    # thinking effort, when supported (OpenAI and OpenRouter); cheap jobs (classification, extraction) run with it off
    # "off" is the YAML spelling of "none" and is stored as "none"
    reasoning: Effort | Literal["off"] | None = None
    max_output_tokens: int = Field(8000, ge=256)  # per call; reasoning tokens count too
    choices: list[str] = []  # OpenRouter only: models the chat picker offers besides `model`

    @field_validator("reasoning")
    @classmethod
    def _off_is_none(cls, v):
        return "none" if v == "off" else v

    @model_validator(mode="after")
    def _zdr_needs_openrouter(self):
        routed = self.zdr or self.only or self.fallbacks or self.choices or self.cache
        if routed and self.provider != "openrouter":
            raise ValueError("zdr, only, fallbacks, choices and cache are OpenRouter options")
        if self.reasoning and self.provider == "ollama":
            raise ValueError("reasoning is an OpenAI and OpenRouter option")
        if self.provider == "openai" and self.reasoning not in (None, "none"):
            # KA-034: OpenAI chat completions refuse tools with any effort but none
            raise ValueError("provider openai takes reasoning: off only; use OpenRouter for more")
        return self


class Price(BaseModel):
    """US dollars per million tokens, for models whose provider reports no cost."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input_per_m: Decimal
    output_per_m: Decimal


class GoogleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    client_file: Path  # OAuth desktop client JSON; used in place, never copied
    # Per account: filled from users/<id>/settings.yaml by user_config; refused in config.yaml.
    drive_folder_id: str | None = None
    sheet_id: str | None = None

    @field_validator("client_file")
    @classmethod
    def _expand(cls, v: Path) -> Path:
        return v.expanduser()


class VoiceConfig(BaseModel):
    """Speech-to-text for the chat mic. base_url can point at a local OpenAI-compatible server."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["openai"] = "openai"
    model: str = "gpt-4o-mini-transcribe"
    base_url: str | None = None
    language: str | None = None  # ISO 639-1, e.g. "en"; unset lets the model detect it


class ExtractionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    every_hours: int = Field(1, ge=1, le=24)  # how often the extraction job runs


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    data_repo: Path
    flags: dict[str, bool] = {}
    models: dict[str, ModelConfig] = {}  # one per task category, plus "local" for --local
    model_mode: ModelMode = "vendor"  # how ka serve uses models.local (flag local_models)
    prices: dict[str, Price] = {}  # model id -> price; lets the loop cost cap see every call
    google: GoogleConfig | None = None
    voice: VoiceConfig = VoiceConfig()
    extraction: ExtractionConfig = ExtractionConfig()
    ui_hosts: list[str] = []
    daily_model_calls: int = Field(500, ge=1)  # per account; chat, loops and intake together
    # Set by server.users.user_config: data_repo then points at users/<user_id> and repo_root at
    # the shared data repo, which holds the database and the denylist.
    user_id: str = ""
    repo_root: Path | None = None
    # server.agent.routing.RoutingStatus, set only by ka serve; copies of this Config keep it.
    _routing: Any = PrivateAttr(default=None)

    @model_validator(mode="before")
    @classmethod
    def _no_private_route(cls, raw):
        if isinstance(raw, dict) and "private_models" in raw:
            raise ValueError(
                "private_models: the private model route was removed on 22 Nov; delete it. "
                "Finance chats now use models.chat like every other chat"
            )
        return raw

    @model_validator(mode="after")
    def _local_mode_needs_flag(self):
        if self.model_mode != "vendor" and not self.flags.get("local_models"):
            raise ValueError(f"model_mode {self.model_mode} needs flag local_models")
        return self

    @field_validator("flags")
    @classmethod
    def _known_flags(cls, v: dict[str, bool]) -> dict[str, bool]:
        from server.flags import FLAGS, REMOVED_FLAGS

        for name in sorted(set(v) & set(REMOVED_FLAGS)):
            raise ValueError(f"flag {name}: {REMOVED_FLAGS[name]}")
        unknown = sorted(set(v) - set(FLAGS))
        if unknown:
            raise ValueError(f"unknown flags: {', '.join(unknown)}")
        return v

    @field_validator("models")
    @classmethod
    def _categories(cls, v: dict[str, ModelConfig]) -> dict[str, ModelConfig]:
        for key in v:
            if key in RENAMED_MODELS:
                raise ValueError(RENAMED_MODELS[key])
            if key not in (*CATEGORIES, "local"):
                raise ValueError(f"models.{key}: use one of {', '.join(CATEGORIES)} or local")
        grading, chat = v.get("grading"), v.get("chat")
        judge = _family(grading.provider, grading.model) if grading else None
        if judge and chat and judge == _family(chat.provider, chat.model):
            # a judge from the same family as the model it grades tends to favour its answers
            raise ValueError("models.grading must be from a different family than models.chat")
        if judge and chat and any(_family("openrouter", m) == judge for m in chat.fallbacks):
            log.warning("models.grading shares a family with a models.chat fallback (%s)", judge)
        if judge and chat and any(_family("openrouter", m) == judge for m in chat.choices):
            raise ValueError("models.chat.choices must not include the grading model's family")
        return v

    @field_validator("data_repo")
    @classmethod
    def _expand(cls, v: Path) -> Path:
        return v.expanduser()

    def model_for(self, category: Category) -> ModelConfig:
        """A missing category uses chat; grading never does (the judge must differ from chat)."""
        if category in self.models:
            return self.models[category]
        if category == "grading":
            raise ConfigError("no models.grading in config.yaml")
        if "chat" not in self.models:
            raise ConfigError("no models.chat in config.yaml")
        return self.models["chat"]

    @property
    def statements_dir(self) -> Path:
        return self.data_repo / "local" / "statements"

    @property
    def finance_dir(self) -> Path:
        return self.data_repo / "local" / "finance"

    @property
    def db_path(self) -> Path:
        return (self.repo_root or self.data_repo) / "local" / "ka.db"

    @property
    def model_catalog_path(self) -> Path:
        """OpenRouter's model records, shared by every account."""
        return (self.repo_root or self.data_repo) / "local" / "model_catalog.json"

    @property
    def google_dir(self) -> Path:
        return self.data_repo / "local" / "google"

    @property
    def denylist_path(self) -> Path:
        """Shared by every account; read by the commit guard (scripts/commit_guard.py)."""
        return (self.repo_root or self.data_repo) / "local" / "denylist.txt"


    @property
    def intake_dir(self) -> Path:
        return self.data_repo / "local" / "intake"

    @property
    def attachments_dir(self) -> Path:
        """Files attached in chat; under local/, never committed."""
        return self.data_repo / "local" / "attachments"


def _family(provider: str, model: str) -> str | None:
    """Text before "/" when there is one; else openai is one family, ollama is the name before ":".

    None (no check) for the set-me placeholder and a bare OpenRouter id."""
    if model == "set-me":
        return None
    if "/" in model:
        return model.split("/", 1)[0]
    if provider == "openai":
        return "openai"
    if provider == "ollama":
        return model.split(":", 1)[0]
    return None


def load_config(path: Path | None = None) -> Config:
    chosen = path or (
        Path(os.environ["KA_CONFIG"]) if "KA_CONFIG" in os.environ else Path("config.yaml")
    )
    if not chosen.is_file():
        raise ConfigError(f"config not found: {chosen}. Copy config.example.yaml to config.yaml")
    try:
        raw = YAML(typ="safe").load(chosen.read_text()) or {}
    except YAMLError as e:
        raise ConfigError(f"{chosen}: invalid YAML") from e
    google = raw.get("google") if isinstance(raw.get("google"), dict) else {}
    for key in ("drive_folder_id", "sheet_id"):
        if google.pop(key, None) is not None:  # each account sets its own in Settings
            log.warning("config.yaml google.%s is ignored: each account sets it in Settings", key)
    per_account = sorted({"user_id", "repo_root"} & set(raw))
    if per_account:  # set per request from the signed-in account, never in the file
        raise ConfigError(f"{chosen}: not allowed in config.yaml: {', '.join(per_account)}")
    try:
        return Config(**raw)
    except ValidationError as e:
        raise ConfigError(f"{chosen}: {e}") from e
