"""Company policy, written as plain code.

This is the only place where a decision is made. The function is pure:
same inputs, same decision, no model involved. Checks run from the
cheapest and safest stop to the action that changes data.
"""
from datetime import date

CLAIM_WINDOW_DAYS = 30
MIN_DELAY_MINUTES = 30
FULL_TIER_MINUTES = 60


def _norm(text):
    return " ".join((text or "").lower().split())


def _escalate(reason):
    return {"action": "escalate", "reason": reason, "percent": None}


def decide(facts, booking, has_attachment, created_at):
    """Return {"action", "reason", "percent"} for one ticket."""
    if facts.get("request_type") != "delay_compensation":
        return _escalate("out_of_scope")
    if not facts.get("booking_ref"):
        return _escalate("no_booking_ref")
    if not has_attachment:
        return {"action": "request_document", "reason": "no_attachment", "percent": None}
    if booking is None:
        return _escalate("booking_not_found")

    same_ref = facts.get("receipt_ref") == facts["booking_ref"]
    same_name = _norm(facts.get("receipt_name")) == _norm(booking["passenger"])
    if not (same_ref and same_name):
        return _escalate("document_mismatch")
    if booking["compensated"]:
        return _escalate("duplicate_claim")

    travel = date.fromisoformat(booking["travel_date"])
    if (created_at - travel).days > CLAIM_WINDOW_DAYS:
        return _escalate("late_claim")

    # The delay comes from the booking system, never from the customer's text.
    delay = booking["delay_minutes"]
    if delay < MIN_DELAY_MINUTES:
        return {"action": "reject_below_threshold", "reason": "delay_under_30_min", "percent": None}
    percent = 50 if delay >= FULL_TIER_MINUTES else 25
    return {"action": "approve_compensation", "reason": f"delay_{delay}_min", "percent": percent}


def outcome_label(decision):
    """Short label used in the audit log and in the evaluation."""
    if decision["action"] == "approve_compensation":
        return f"approve_{decision['percent']}"
    return decision["action"]
