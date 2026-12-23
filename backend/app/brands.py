"""Per-brand settings (tone, allowed actions, languages), loaded from brands.yaml."""

import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

BRANDS_YAML = str(Path(__file__).with_name("brands.yaml"))

ALL_ACTIONS = ("reattempt", "address", "prepaid", "rto")
ALL_LANGS = ("en", "hinglish", "hi", "ta")


@dataclass(frozen=True)
class BrandConfig:
    tone: str = "friendly"
    allowed_actions: tuple[str, ...] = ALL_ACTIONS
    languages: tuple[str, ...] = ALL_LANGS

    def reply_language(self, lang: str) -> str:
        return lang if lang in self.languages else "en"


@lru_cache
def _load(path: str) -> dict[str, dict]:
    return yaml.safe_load(Path(path).read_text()) or {}


def demo_brand(awb: str) -> str:
    """A configured brand picked from the AWB, stable across polls (crc32, not hash(): that changes per process)."""
    names = sorted(k for k in _load(BRANDS_YAML) if k != "default")
    return names[zlib.crc32(awb.encode()) % len(names)]


def get_brand_config(brand: str, path: str = BRANDS_YAML) -> BrandConfig:
    data = _load(path)
    merged = {**data.get("default", {}), **(data.get(brand) or {})}
    return BrandConfig(
        tone=merged.get("tone", "friendly"),
        allowed_actions=tuple(merged.get("allowed_actions", ALL_ACTIONS)),
        languages=tuple(merged.get("languages", ALL_LANGS)),
    )
