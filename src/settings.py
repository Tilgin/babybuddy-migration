from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


def _require(name: str) -> str:
    val = os.getenv(name)
    if not val:
        raise RuntimeError(f"Missing required env var: {name}")
    return val


# BabyBuddy
BABYBUDDY_URL: str = _require("BABYBUDDY_URL").rstrip("/")
BABYBUDDY_API_KEY: str = _require("BABYBUDDY_API_KEY")
CHILD_ID: int = int(_require("CHILD_ID"))

# Timezone
TIMEZONE: str = os.getenv("TIMEZONE", "Europe/Tallinn")
