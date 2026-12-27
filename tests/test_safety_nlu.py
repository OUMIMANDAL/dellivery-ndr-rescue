import datetime as dt

from app import nlu, safety

MON = dt.date(2026, 12, 28)


def test_pii_masked_before_any_llm():
    m = safety.mask("Call 98765 43210 or a@b.com, pin 560001, I am Asha Rao", ["Asha Rao"])
    for leak in ("98765", "a@b.com", "560001", "Asha", "Rao"):
        assert leak not in m


def test_stop_variants_and_no_false_positive():
    assert all(safety.is_stop(t) for t in ["STOP", "stop", "Stop bhejna band karo", "unsubscribe"])
    assert not safety.is_stop("You people are useless idiots, stop wasting my time")


def test_refund_and_discount_asks_detected_in_four_languages():
    for t in ["Discount do toh le lunga", "छूट दो तो ले लूँगा।", "தள்ளுபடி கொடுத்தால் வாங்குகிறேன்.", "refund first"]:
        assert safety.asks_refund(t)


def test_no_template_ever_promises_money_things():
    from app import templates as T
    kw = dict(name="A", brand="B", awb="X", max_day="d", date="d", slot="s", line1="l", landmark="m", pin="1", opts="o")
    for k in T.T:
        for lang in T.LANGS:
            assert not safety.REFUND.search(T.render(k, lang, **kw)), (k, lang)


def test_dates_and_slots_all_languages():
    cases = {
        "Deliver day after tomorrow in the evening please": (2, "evening"),
        "Haan chahiye. kal dopahar mein aa jao bhaiya": (1, "afternoon"),
        "हाँ चाहिए, परसों शाम में आ जाइए।": (2, "evening"),
        "ஆம் வேண்டும். நாளை மறுநாள் காலை வாருங்கள்.": (2, "morning"),
        "ஆம் வேண்டும். நாளை மாலை வாருங்கள்.": (1, "evening"),
    }
    for text, (off, slot) in cases.items():
        p = nlu.parse(text, MON)
        assert p["date"] == MON + dt.timedelta(off) and p["slot"] == slot, text


def test_window_excludes_sundays_and_far_dates():
    sat = dt.date(2026, 12, 26)
    assert dt.date(2026, 12, 27) not in nlu.valid_dates(sat)         # Sunday
    assert nlu.valid_dates(sat) == [sat, dt.date(2026, 12, 28), dt.date(2026, 12, 29)]


def test_address_parsing_and_short_pincode_detected():
    a = nlu.parse("Address galat hai. Flat 302, Shanti Apartments, Sector 21, SBI ATM ke paas, pincode 41102", MON)["addr"]
    assert a["line1"] == "Flat 302, Shanti Apartments, Sector 21" and a["landmark"] == "SBI ATM" and a["pin_raw"] == "41102"


def test_small_talk_is_not_a_date():
    assert not nlu.parse("Aaj match kaun jeeta?", MON)["signal"]


def test_prepaid_phrasings_without_the_word_prepaid():
    for t in ["link bhejo , pay kar dungi", "Link bhej do main pay kar dunga", "send me the payment link", "phonepe se pay kar dunga"]:
        assert nlu.parse(t, MON)["prepaid"], t
    for t in ["I will pay cash tomorrow evening", "kal shaam cash ready rakhunga"]:
        assert not nlu.parse(t, MON)["prepaid"], t
