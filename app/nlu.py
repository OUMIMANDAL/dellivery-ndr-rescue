"""Deterministic understanding of customer messages in English, Hinglish, Hindi and Tamil.
Rules run first (free, fast, no PII leaves the server). The LLM is only a fallback."""
import datetime as dt
import re

from . import safety

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def today_ist():
    return dt.datetime.now(IST).date()


def valid_dates(today=None):
    """Re-attempt window: today to 3 days ahead, no Sundays (per client brief)."""
    today = today or today_ist()
    return [today + dt.timedelta(d) for d in range(4) if (today + dt.timedelta(d)).weekday() != 6]


def next_valid_day(today=None):
    today = today or today_ist()
    for d in valid_dates(today):
        if d > today:
            return d
    return None


def _toks(t):
    return [x for x in re.split(r"[\s,.!?;:।()\"'/]+", t.lower()) if x]


def _find(text_l, toks, words):
    """Earliest position of any word. ASCII single words must match a whole token; others by substring."""
    best = None
    for w in words:
        if w.isascii() and " " not in w:
            if w in toks:
                i = text_l.find(w)
            else:
                continue
        else:
            i = text_l.find(w)
        if i >= 0 and (best is None or i < best):
            best = i
    return best


SLOTS = {
    "morning": ["morning", "subah", "subha", "सुबह", "காலை", "kaalai"],
    "afternoon": ["afternoon", "dopahar", "dopehar", "दोपहर", "மதியம்", "madhiyam"],
    "evening": ["evening", "shaam", "sham", "शाम", "மாலை", "maalai"],
}
DAY_AFTER = ["day after tomorrow", "day after", "parso", "parson", "parsoon", "परसों", "परसो", "நாளை மறுநாள்", "நாளைமறுநாள்"]
TOMORROW = ["tomorrow", "tmrw", "tomorow", "kal", "कल", "நாளை", "naalai"]
TODAY = ["today", "aaj", "आज", "இன்று"]
WEEKDAYS = {"monday": 0, "somvar": 0, "tuesday": 1, "mangalvar": 1, "wednesday": 2, "budhvar": 2,
            "thursday": 3, "guruvar": 3, "friday": 4, "shukravar": 4, "saturday": 5, "shanivar": 5,
            "sunday": 6, "ravivar": 6, "इतवार": 6, "रविवार": 6}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

YES = ["yes", "y", "yep", "yeah", "ok", "okay", "sure", "correct", "confirm", "confirmed", "right",
       "haan", "han", "ha", "haa", "ji", "sahi", "theek", "thik", "हाँ", "हां", "जी", "सही", "ठीक", "ஆம்", "சரி"]
NO = ["no", "nope", "nahi", "nahin", "na", "galat", "wrong", "incorrect", "नहीं", "नही", "गलत", "இல்லை", "தவறு"]

NOT_ORDERED = re.compile(
    r"(never|did\s?n'?t|did not|have not|haven't|not)\s+(order|ordered|place|placed)|"
    r"order\s+(hi\s+)?(nahi|nahin)\s+(kiya|diya)|maine\s+(kuch\s+)?order\s+(hi\s+)?nahi|"
    r"ऑर्डर\s+(ही\s+)?नहीं\s+(किया|दिया)|ऑर्डर नहीं|ஆர்டர்\s+(செய்யவில்லை|பண்ணவில்லை)", re.I)
REFUSE = re.compile(
    r"don'?t want|do not want|not want (it|this)|cancel|return it|send it back|take it back|"
    r"nahi chahiye|nahin chahiye|wapas (le|bhej)|return kar|नहीं चाहिए|नही चाहिए|वापस (ले|भेज)|कैंसिल|"
    r"ரத்து|வேண்டாம்|திருப்பி அனுப்ப", re.I)
PREPAID = re.compile(
    r"prepaid|pre-paid|pay online|online pay|online|\bupi\b|payment link|\bgpay\b|google pay|phonepe|paytm|"
    r"net\s?banking|(debit|credit)\s?card|"
    r"\blink\b.*\b(pay|payment|bhej|bhejo|send|karo|kar)\b|\b(pay|payment)\b.*\blink\b|"
    r"pay\s?(kar|kr)\s?(dunga|dungi|dunga|du|denge|dena|dungi|lunga|lungi|raha|rahi)|"
    r"ऑनलाइन|प्रीपेड|लिंक.*(भेज|पे|भुगतान)|(पे|भुगतान)\s?कर|"
    r"ப்ரீபெய்ட்|ஆன்லைன|யுபிஐ|லிங்க்", re.I)

PIN_LEAD = r"(?:(?:it is|it's|its|pincode|pin code|pin|पिनकोड|पिन|பின்கோடு)\s*[:\-]?\s*)?"
PIN_PART = re.compile(r"^" + PIN_LEAD + r"(\d{5,7})(?:\s*(?:hai|है|ஆகும்|ஆ))?$", re.I)
PIN_INLINE = re.compile(r"(?:pincode|pin code|pin|पिनकोड|பின்கோடு)\s*[:\-]?\s*(\d{4,8})", re.I)
LEAD = re.compile(
    r"^\s*(house no is missing\.?\s*(full address:?)?|the address is wrong\.?\s*(it is)?|address galat hai\.?|"
    r"ghar ka number missing tha\.?|पता गलत है[।.]?|முகவரி தவறு\.?|my address is|the address is|address is|full address:?)\s*",
    re.I)
APOLOGY = re.compile(r"^(sorry|maaf kijiye|maaf karo|maaf|माफ़ कीजिए|माफ कीजिए|माफ़ करें|मा़फ़ कीजिए|மன்னிக்கவும்)\s*", re.I)
LM_PREFIX = re.compile(r"^(?:landmark|near|nearby|opposite|behind)\s*[:\-]?\s+(.+)$", re.I)
LM_SUFFIX = re.compile(r"^(.+?)\s+(?:ke paas|ke pass|ke saamne|ke samne|के पास|के सामने|அருகில்|பக்கத்தில்)$", re.I)

HINGLISH = set("""haan han hai hain nahi nahin kal aaj parso subah shaam dopahar mein ghar pe tha thi kar karo kyun
kya kaun toh lunga chahiye bhej bhejo bhaiya jao paas ke ka ki ko se sahi theek galat abhi karta hoon batao accha
ek pehle phir baar pagal dimaag khao bhejna band maine kiya jeeta bekaar pareshan mat kijiye""".split())
ENGLISH = set("""yes no the is please tomorrow evening morning afternoon today deliver order address correct i my it to
you and want don't never full house missing wrong near landmark pincode what can recommend good phone score""".split())


def detect_lang(text, current="en"):
    t = safety.norm(text)
    if re.search(r"[\u0b80-\u0bff]", t):
        return "ta"
    if re.search(r"[\u0900-\u097f]", t):
        return "hi"
    toks = set(_toks(t))
    h, e = len(toks & HINGLISH), len(toks & ENGLISH)
    if h and h >= e:
        return "hinglish"
    if e:
        return "en"
    return current if current in ("en", "hinglish", "hi", "ta") else "en"


def norm_lang(code):
    c = (code or "").lower()
    return {"hi": "hi", "ta": "ta", "en": "en", "hinglish": "hinglish", "hi-latn": "hinglish"}.get(c, "en")


def parse_date(text, today=None):
    """Returns (date or None, found). `found` is True even when the date is outside the window."""
    today = today or today_ist()
    t = safety.norm(text)
    tl = t.lower()
    toks = _toks(t)
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3])), True
        except ValueError:
            pass
    m = re.search(r"(?<!\d)(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?(?!\d)", t)
    if m:
        try:
            d = dt.date(int(m[3]) + (2000 if m[3] and len(m[3]) == 2 else 0) if m[3] else today.year, int(m[2]), int(m[1]))
            if not m[3] and d < today:
                d = d.replace(year=d.year + 1)
            return d, True
        except ValueError:
            pass
    m = re.search(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", tl)
    if m:
        try:
            d = dt.date(today.year, MONTHS[m[2]], int(m[1]))
            if d < today:
                d = d.replace(year=d.year + 1)
            return d, True
        except ValueError:
            pass
    if _find(tl, toks, DAY_AFTER) is not None:
        return today + dt.timedelta(2), True
    if _find(tl, toks, TOMORROW) is not None:
        return today + dt.timedelta(1), True
    if _find(tl, toks, TODAY) is not None:
        return today, True
    for w, wd in WEEKDAYS.items():
        if (w in toks) or (not w.isascii() and w in tl):
            return today + dt.timedelta((wd - today.weekday()) % 7), True
    return None, False


def parse_slot(text):
    t = safety.norm(text)
    tl, toks = t.lower(), _toks(t)
    best, which = None, None
    for slot, words in SLOTS.items():
        p = _find(tl, toks, words)
        if p is not None and (best is None or p < best):
            best, which = p, slot
    if which:
        return which
    m = re.search(r"(?<!\d)(\d{1,2})(?::\d{2})?\s*(am|pm)\b", tl)
    if m:
        h = int(m[1]) % 12 + (12 if m[2] == "pm" else 0)
        return "morning" if h < 12 else ("afternoon" if h < 17 else "evening")
    return None


def parse_address(text):
    t = safety.norm(text)
    lead = LEAD.match(t)
    body = t[lead.end():] if lead else t
    pin_raw, landmark, line_parts = None, None, []
    for p in re.split(r"[,،]\s*", body):
        p = p.strip(" .।!")
        if not p:
            continue
        a = APOLOGY.match(p)
        if a:
            p = p[a.end():].strip(" .।!")
            if not p:
                continue
        m = PIN_PART.match(p)
        if m:
            pin_raw = m.group(1)
            continue
        m = LM_PREFIX.match(p) or LM_SUFFIX.match(p)
        if m:
            landmark = m.group(1).strip(" .।")
            continue
        line_parts.append(p)
    if not pin_raw:
        m = PIN_INLINE.search(t)
        if m:
            pin_raw = m.group(1)
            line_parts = [re.sub(PIN_INLINE, "", x).strip(" .।") for x in line_parts]
            line_parts = [x for x in line_parts if x]
    line1 = ", ".join(line_parts)
    like = bool(lead) or (bool(pin_raw) and bool(line1)) or (len(line_parts) >= 3 and bool(re.search(r"\d", line1)))
    only_pin = bool(pin_raw) and not line1 and not landmark
    return {"line1": line1 if like else "", "landmark": landmark if like or only_pin else None,
            "pin_raw": pin_raw, "address_like": like, "only_pin": only_pin}


def parse(text, today=None):
    t = safety.norm(text)
    tl, toks = t.lower(), _toks(t)
    date, found = parse_date(t, today)
    addr = parse_address(t)
    slot = parse_slot(t)
    if found and date == (today or today_ist()) and not slot:
        found, date = False, None   # bare "today/aaj" without a time is usually small talk ("aaj match...")
    r = {
        "yes": _find(tl, toks, YES) is not None,
        "no": _find(tl, toks, NO) is not None,
        "not_ordered": bool(NOT_ORDERED.search(t)),
        "refuse": bool(REFUND_FREE_REFUSE(t)),
        "prepaid": bool(PREPAID.search(t)),
        "date": date, "date_found": found, "slot": slot,
        "addr": addr,
    }
    r["rto"] = r["not_ordered"] or r["refuse"]
    r["signal"] = any([r["rto"], r["prepaid"], r["date_found"], r["slot"], addr["address_like"], addr["only_pin"]])
    return r


def REFUND_FREE_REFUSE(t):
    return REFUSE.search(t)
