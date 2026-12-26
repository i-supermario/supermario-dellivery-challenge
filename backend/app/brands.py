"""Per-brand settings (tone, allowed actions, languages).

The defaults live here in code. A brand's overrides live in the brand_settings table and are edited from the ops
console. They are read on every use (no cache), so an edit applies from the customer's next message, in every process.
"""

import zlib
from dataclasses import dataclass
from typing import Literal, get_args

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import BrandSetting

Tone = Literal["friendly", "formal"]
Action = Literal["reattempt", "address", "prepaid", "rto"]
Lang = Literal["en", "hinglish", "hi", "ta"]

TONES: tuple[str, ...] = get_args(Tone)
ALL_ACTIONS: tuple[str, ...] = get_args(Action)
ALL_LANGS: tuple[str, ...] = get_args(Lang)


@dataclass(frozen=True)
class BrandConfig:
    tone: str = "friendly"
    allowed_actions: tuple[str, ...] = ALL_ACTIONS
    languages: tuple[str, ...] = ALL_LANGS

    def reply_language(self, lang: str) -> str:
        return lang if lang in self.languages else "en"


DEFAULT = BrandConfig()


def merge(row: BrandSetting | None) -> BrandConfig:
    """The effective config: the row's overrides on top of the defaults."""
    if row is None:
        return DEFAULT
    return BrandConfig(
        tone=row.tone or DEFAULT.tone,
        allowed_actions=tuple(row.allowed_actions or DEFAULT.allowed_actions),
        languages=tuple(row.languages or DEFAULT.languages),
    )


def get_brand_config(db: Session | None, brand: str) -> BrandConfig:
    if db is None or not brand:
        return DEFAULT
    return merge(db.scalar(select(BrandSetting).where(BrandSetting.brand == brand)))


def demo_brand(db: Session, awb: str) -> str | None:
    """A configured brand picked from the AWB, stable across polls (crc32, not hash(): that changes per process)."""
    names = sorted(db.scalars(select(BrandSetting.brand)))
    return names[zlib.crc32(awb.encode()) % len(names)] if names else None
