"""Settings, read from an optional atiende.toml. Every setting has a default that works."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - exercised on Python 3.10 in CI
    import tomli as tomllib

CONFIG_NAME = "atiende.toml"

HANDOFF_EN = (
    "I don't want to guess on this one, so I've passed your question to a person on our team. "
    "Leave your email and they'll get back to you."
)
HANDOFF_ES = (
    "Prefiero no adivinar con esta pregunta, así que se la pasé a una persona del equipo. "
    "Déjanos tu correo y te responderán."
)
EMPTY_EN = "Type your question and I'll look it up in our help pages."
EMPTY_ES = "Escribe tu pregunta y la busco en nuestras páginas de ayuda."


@dataclass
class LLMSettings:
    """Any OpenAI-compatible chat endpoint: OpenAI, Ollama, LM Studio, OpenRouter, Groq..."""

    model: str = ""
    base_url: str = "https://api.openai.com/v1"
    api_key_env: str = "OPENAI_API_KEY"
    timeout: float = 30.0

    @property
    def enabled(self) -> bool:
        return bool(self.model)


@dataclass
class Config:
    name: str = "Support"
    root: Path = field(default_factory=Path.cwd)
    knowledge: Path = Path("knowledge")
    data: Path = Path(".atiende")
    checks: Path = Path("checks.json")
    language: str = "auto"
    min_coverage: float = 0.6
    min_score: float = 0.5
    top_k: int = 3
    max_answer_chars: int = 600
    handoff_en: str = HANDOFF_EN
    handoff_es: str = HANDOFF_ES
    webhook_url: str = ""
    allowed_origins: list[str] = field(default_factory=lambda: ["*"])
    rate_limit: int = 20
    llm: LLMSettings = field(default_factory=LLMSettings)

    def path(self, value: Path) -> Path:
        return value if value.is_absolute() else self.root / value

    @property
    def knowledge_dir(self) -> Path:
        return self.path(self.knowledge)

    @property
    def data_dir(self) -> Path:
        return self.path(self.data)

    @property
    def checks_file(self) -> Path:
        return self.path(self.checks)

    def handoff_message(self, language: str) -> str:
        return self.handoff_es if language == "es" else self.handoff_en


def _number(table: dict, key: str, default: float, low: float, high: float) -> float:
    value = table.get(key, default)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not low <= value <= high:
        raise ValueError(f"{key} must be a number between {low} and {high}")
    return value


def load_config(path: str | Path | None = None) -> Config:
    """Load `path`, or ./atiende.toml if it exists, or return the defaults."""
    file = Path(path) if path else Path.cwd() / CONFIG_NAME
    if not file.exists():
        if path:
            raise FileNotFoundError(f"config file not found: {file}")
        return Config()
    with file.open("rb") as handle:
        raw = tomllib.load(handle)
    handoff, server, llm = (
        raw.get("handoff", {}),
        raw.get("server", {}),
        raw.get("llm", {}),
    )
    language = raw.get("language", "auto")
    if language not in ("auto", "en", "es"):
        raise ValueError('language must be "auto", "en" or "es"')
    origins = server.get("allowed_origins", ["*"])
    if not isinstance(origins, list) or not all(isinstance(o, str) for o in origins):
        raise ValueError("server.allowed_origins must be a list of strings")
    return Config(
        name=str(raw.get("name", "Support")),
        root=file.resolve().parent,
        knowledge=Path(raw.get("knowledge", "knowledge")),
        data=Path(raw.get("data", ".atiende")),
        checks=Path(raw.get("checks", "checks.json")),
        language=language,
        min_coverage=_number(raw, "min_coverage", 0.6, 0.0, 1.0),
        min_score=_number(raw, "min_score", 0.5, 0.0, 100.0),
        top_k=int(_number(raw, "top_k", 3, 1, 10)),
        max_answer_chars=int(_number(raw, "max_answer_chars", 600, 80, 5000)),
        handoff_en=str(handoff.get("message_en", HANDOFF_EN)),
        handoff_es=str(handoff.get("message_es", HANDOFF_ES)),
        webhook_url=str(handoff.get("webhook_url", "")),
        allowed_origins=origins,
        rate_limit=int(_number(server, "rate_limit", 20, 0, 10_000)),
        llm=LLMSettings(
            model=str(llm.get("model", "")),
            base_url=str(llm.get("base_url", "https://api.openai.com/v1")).rstrip("/"),
            api_key_env=str(llm.get("api_key_env", "OPENAI_API_KEY")),
            timeout=_number(llm, "timeout", 30.0, 1.0, 600.0),
        ),
    )
