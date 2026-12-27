import re

PHONE_RE = re.compile(r"\b(?:\+91[\-\s]?)?[6-9]\d{9}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PIN_RE = re.compile(r"\b\d{6}\b")

DISCOUNT_WORDS = ("discount", "coupon", "promo", "refund", "cashback", "chhoot", "kam karo", "offer")
OPT_OUT_WORDS = ("stop", "unsubscribe", "opt out", "opt-out", "dont message", "don't message")
CONFIRM_WORDS = ("yes", "y", "haan", "ha", "ok", "okay", "confirm", "sure", "sari", "aam")
REJECT_WORDS = ("no", "nahi", "nahin", "cancel", "wrong", "galat")
ABUSE_WORDS = ("idiot", "stupid", "scam", "fraud", "bc", "mc", "bhenchod", "madarchod")

def mask_pii(text: str) -> str:
    text = PHONE_RE.sub("[PHONE]", text)
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = PIN_RE.sub("[PIN]", text)
    return text

def is_opt_out(text: str) -> bool:
    t = text.strip().lower()
    return t == "stop" or any(w in t for w in OPT_OUT_WORDS)

def is_discount_demand(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in DISCOUNT_WORDS)

def is_abuse(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in ABUSE_WORDS)

def is_confirmation(text: str) -> bool:
    t = text.strip().lower()
    return t in CONFIRM_WORDS or any(t.startswith(w + " ") for w in CONFIRM_WORDS)

def is_rejection(text: str) -> bool:
    t = text.strip().lower()
    return t in REJECT_WORDS or any(t.startswith(w + " ") for w in REJECT_WORDS)
