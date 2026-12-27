"""G2: per-brand config. allowed_actions and languages are enforced by the agent; tone is stored and
shown but does not change wording yet (replies are fixed, reviewed templates)."""
import json
import os

_PATH = os.getenv("BRANDS_FILE", os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "brands.json"))


def _load():
    try:
        return json.load(open(_PATH, encoding="utf-8"))
    except (OSError, ValueError):
        return {"default": {"tone": "friendly", "allowed_actions": ["reattempt", "address", "prepaid", "rto"],
                            "languages": ["en", "hinglish", "hi", "ta"]}, "brands": {}}


_CFG = _load()


def get(brand):
    return {**_CFG["default"], **_CFG.get("brands", {}).get(brand or "", {})}
