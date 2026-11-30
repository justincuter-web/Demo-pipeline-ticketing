from datetime import date

from pipeline.rules import decide, outcome_label
from pipeline.switches import load_switches

CREATED = date(2026, 11, 20)


def booking(**changes):
    base = {"passenger": "Anna Keller", "travel_date": "2026-11-10", "fare": 40.0,
            "delay_minutes": 75, "compensated": False}
    return base | changes


def facts(**changes):
    base = {"request_type": "delay_compensation", "booking_ref": "NL-12345",
            "receipt_ref": "NL-12345", "receipt_name": "Anna Keller"}
    return base | changes


def label(f=None, b="default", attachment=True):
    b = booking() if b == "default" else b
    return outcome_label(decide(f or facts(), b, attachment, CREATED))


def test_long_delay_gets_half_fare():
    assert label() == "approve_50"


def test_medium_delay_gets_quarter_fare():
    assert label(b=booking(delay_minutes=30)) == "approve_25"
    assert label(b=booking(delay_minutes=59)) == "approve_25"
    assert label(b=booking(delay_minutes=60)) == "approve_50"


def test_short_delay_is_rejected():
    assert label(b=booking(delay_minutes=29)) == "reject_below_threshold"


def test_missing_receipt_asks_for_it():
    assert label(attachment=False) == "request_document"


def test_everything_unusual_goes_to_a_person():
    cases = {
        "out_of_scope": dict(f=facts(request_type="other")),
        "no_booking_ref": dict(f=facts(booking_ref=None)),
        "booking_not_found": dict(b=None),
        "document_mismatch": dict(f=facts(receipt_name="Someone Else")),
        "duplicate_claim": dict(b=booking(compensated=True)),
        "late_claim": dict(b=booking(travel_date="2026-10-01")),
    }
    for reason, kwargs in cases.items():
        b = kwargs.get("b", booking())
        decision = decide(kwargs.get("f", facts()), b, True, CREATED)
        assert decision["action"] == "escalate"
        assert decision["reason"] == reason


def test_name_check_ignores_case_and_spacing():
    assert label(f=facts(receipt_name="  anna   KELLER ")) == "approve_50"


def test_claim_window_boundary():
    assert label(b=booking(travel_date="2026-10-21")) == "approve_50"   # 30 days
    assert label(b=booking(travel_date="2026-10-20")) == "escalate"     # 31 days


def test_branches_start_off():
    assert not any(load_switches(env={}).values())
    assert load_switches(env={"SWITCH_REQUEST_DOCUMENT": "on"})["request_document"]
    assert all(load_switches(env={}, enable=("all",)).values())
