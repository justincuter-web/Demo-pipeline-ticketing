"""Stand-ins for the two outside systems: the help desk and the booking system.

In a real deployment these would be API clients. Here they keep everything
in memory so the demo runs with no accounts and no network.
"""
import json
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"


class MockBookingSystem:
    """Source of truth for bookings. The only system the pipeline writes to."""

    def __init__(self, path=DATA / "bookings.json"):
        self.bookings = json.loads(Path(path).read_text())
        self.writes = []

    def get(self, ref):
        return self.bookings.get(ref)

    def add_compensation(self, ref, percent):
        booking = self.bookings[ref]
        if booking["compensated"]:
            raise ValueError(f"{ref} already compensated")
        amount = round(booking["fare"] * percent / 100, 2)
        booking["compensated"] = True
        self.writes.append({"booking_ref": ref, "percent": percent, "amount": amount})
        return amount


class MockHelpdesk:
    """Where tickets come from and where replies go."""

    def __init__(self, path=DATA / "tickets.jsonl"):
        with open(path) as f:
            self.tickets = [json.loads(line) for line in f]
        self.replies = []
        self.escalations = []

    def reply(self, ticket_id, text):
        self.replies.append({"ticket_id": ticket_id, "text": text})

    def escalate(self, ticket_id, diagnosis):
        self.escalations.append({"ticket_id": ticket_id, "diagnosis": diagnosis})
