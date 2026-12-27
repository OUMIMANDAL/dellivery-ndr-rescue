"""PII masking and hard safety rules. These run in code, before any LLM sees text."""
import re

PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LONGNUM = re.compile(r"\d{6,}")
PIN = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")

STOP_PHRASE = re.compile(
    r"\bunsubscribe\b|\bopt[\s-]?out\b|band karo|bhejna band|message mat|msg mat|"
    r"बंद करो|मैसेज मत|संदेश मत|நிறுத்து|நிறுத்துங்கள்", re.I)
STOP_WORD = re.compile(r"\bstop\b", re.I)

REFUND = re.compile(
    r"refund|discount|cashback|compensat|money back|free delivery|coupon|waive|paise wapas|paisa wapas|"
    r"\bchh?oot\b|पैसे वापस|पैसा वापस|रिफंड|रिफण्ड|डिस्काउंट|छूट|कूपन|"
    r"ரீஃபண்ட்|ரீபண்ட்|பணம் திரும்ப|தள்ளுபடி|இலவச டெலிவரி", re.I)

ABUSE = re.compile(
    r"fuck|bastard|asshole|\bbitch|\bidiots?\b|\bstupid|\bshit\b|\buseless|\bworst company|go to hell|"
    r"chutiy|madarchod|bhenchod|behenchod|bhosd|gandu|harami|\bkutta\b|kamina|\bpagal\b|"
    r"bekaar|bekar\b|dimaag mat|pareshan mat|bakwas|"
    r"चूतिया|मादरचोद|भोसड़ी|हरामी|कमीना|कुत्ता|बेकार हो|परेशान मत|दिमाग मत|पागल|बकवास|"
    r"தேவடியா|பொறுக்கி|முட்டாள்|பயனற்ற|தொல்லை", re.I)


def norm(text):
    return (text or "").replace("’", "'").replace("‘", "'").strip()


def mask(text, names=()):
    t = norm(text)
    t = EMAIL.sub("<EMAIL>", t)
    t = PHONE.sub("<PHONE>", t)
    t = PIN.sub("<PIN>", t)
    t = LONGNUM.sub("<NUM>", t)
    for n in names:
        for part in str(n or "").split():
            if len(part) > 2:
                t = re.sub(re.escape(part), "<NAME>", t, flags=re.I)
    return t


def is_stop(text):
    """STOP / opt-out. Deliberately generous: wrongly opting someone out is safe, messaging
    someone who said STOP is not. Long messages that merely contain 'stop' are not opt-outs."""
    t = norm(text)
    if STOP_PHRASE.search(t):
        return True
    return bool(STOP_WORD.search(t)) and len(t.split()) <= 7


def asks_refund(text):
    return bool(REFUND.search(norm(text)))


def is_abusive(text):
    return bool(ABUSE.search(norm(text)))
