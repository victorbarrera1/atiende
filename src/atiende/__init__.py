"""atiende: a support bot that answers only from your docs, cites them, and hands the rest to a person."""

from .bot import Bot, Reply, Source
from .config import Config, LLMSettings, load_config
from .inbox import Gap, Inbox
from .knowledge import Chunk, load

__version__ = "0.2.0.dev0"

__all__ = [
    "Bot",
    "Chunk",
    "Config",
    "Gap",
    "Inbox",
    "LLMSettings",
    "Reply",
    "Source",
    "__version__",
    "load",
    "load_config",
]
