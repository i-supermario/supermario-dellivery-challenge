"""PII masking for anything that leaves our system (LLM prompts) or lands in logs."""

import re
from collections.abc import MutableMapping
from typing import Any

_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PII_KEYS = {"phone", "customer_phone", "name", "customer_name", "email", "address", "line1", "tms_api_key", "api_key"}


def mask(text: str, names: list[str] | None = None) -> str:
    """Replace phone numbers, emails and the customer's known name parts."""
    if not text:
        return text
    out = _PHONE.sub("<PHONE>", text)
    out = _EMAIL.sub("<EMAIL>", out)
    for name in names or []:
        for part in name.split():
            if len(part) >= 3:
                out = re.sub(rf"\b{re.escape(part)}\b", "<NAME>", out, flags=re.I)
    return out


def mask_phone_for_display(phone: str) -> str:
    return phone[:2] + "******" + phone[-2:] if len(phone) >= 6 else "******"


def structlog_pii_processor(_logger: Any, _method: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """Drop known PII fields and mask phone/email patterns in every log line."""
    for key in list(event_dict):
        value = event_dict[key]
        if key in PII_KEYS:
            event_dict[key] = "<redacted>"
        elif isinstance(value, str):
            event_dict[key] = mask(value)
    return event_dict
