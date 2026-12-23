"""Print what the TMS holds for a shipment, using TMS_BASE_URL and TMS_API_KEY from backend/.env.

    uv run python scripts/tms_show.py DLVS446CE622      (or: make tms AWB=DLVS446CE622)
"""

import json
import os
import sys

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
s = get_settings()
resp = httpx.get(f"{s.tms_base_url}/v1/shipments/{sys.argv[1]}",
                 headers={"Authorization": f"Bearer {s.tms_api_key}"}, timeout=15)
print(resp.status_code, json.dumps(resp.json(), indent=2, ensure_ascii=False))
