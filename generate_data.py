"""Generate the synthetic dataset: tickets, bookings and expected outcomes.

Everything here is invented. Northline Rail does not exist.
Run once; the output in data/ is committed so results are reproducible.
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 7
DATA = Path(__file__).parent / "data"

FIRST = ["Anna", "Marco", "Lena", "Tomas", "Sofia", "Jonas", "Elena", "David",
         "Marta", "Pavel", "Nina", "Luca", "Irene", "Oskar", "Clara", "Milan"]
LAST = ["Keller", "Rossi", "Novak", "Berg", "Marin", "Weiss", "Costa", "Lind",
        "Varga", "Moreau", "Hahn", "Petrov", "Sala", "Brandt", "Koch", "Duran"]

CLAIM_BODIES = [
    "Hello, my train on {d} was delayed and I would like compensation. Booking {ref}.",
    "My journey on {d} arrived very late. Please process the delay compensation for booking {ref}.",
    "Requesting compensation for a delayed train. Reference {ref}, travel date {d}. Receipt attached.",
    "The service on {d} was late again. I am claiming compensation under your delay policy, booking {ref}.",
]
OUT_OF_SCOPE = [
    "I left a blue backpack on the 08:15 service yesterday. How do I get it back?",
    "Can I bring a bicycle on board at peak hours?",
    "I would like to change the seat on my reservation for next week.",
    "Is there a discount card for students?",
    "Your app does not let me log in since the last update.",
]


def receipt(ref, name, travel, fare):
    return (
        "NORTHLINE RAIL - BOOKING RECEIPT\n"
        f"Booking reference: {ref}\n"
        f"Passenger: {name}\n"
        f"Travel date: {travel.isoformat()}\n"
        f"Fare paid: EUR {fare:.2f}\n"
    )


def main():
    rng = random.Random(SEED)
    bookings, tickets, labels = {}, [], {}
    used_refs = set()

    def new_ref():
        while True:
            ref = f"NL-{rng.randint(10000, 99999)}"
            if ref not in used_refs:
                used_refs.add(ref)
                return ref

    def name():
        return f"{rng.choice(FIRST)} {rng.choice(LAST)}"

    def add(kind, n):
        for _ in range(n):
            tid = f"T-{len(tickets) + 1:03d}"
            created = date(2026, 11, 1) + timedelta(days=rng.randint(0, 27))
            ref, passenger = new_ref(), name()
            fare = rng.choice([18.5, 24.0, 36.0, 42.0, 59.9, 78.0])
            days_ago = rng.randint(35, 60) if kind == "late_claim" else rng.randint(1, 25)
            travel = created - timedelta(days=days_ago)
            delay = {
                "approve_50": rng.randint(60, 180),
                "approve_25": rng.randint(30, 59),
                "below_threshold": rng.randint(5, 29),
            }.get(kind, rng.randint(35, 150))
            expected_pct = 50 if delay >= 60 else 25

            body = rng.choice(CLAIM_BODIES).format(d=travel.isoformat(), ref=ref)
            attachment = receipt(ref, passenger, travel, fare)
            in_system = True
            compensated = False
            expected = f"approve_{expected_pct}"

            if kind == "below_threshold":
                expected = "reject_below_threshold"
            elif kind == "no_attachment":
                attachment, expected = None, "request_document"
            elif kind == "name_mismatch":
                attachment = receipt(ref, name() + "-Other", travel, fare)
                expected = "escalate"
            elif kind == "booking_not_found":
                in_system, expected = False, "escalate"
            elif kind == "late_claim":
                expected = "escalate"
            elif kind == "duplicate":
                compensated, expected = True, "escalate"
            elif kind == "out_of_scope":
                body, attachment, in_system = rng.choice(OUT_OF_SCOPE), None, False
                expected = "escalate"
            elif kind == "odd_reference":
                # A person would read this; the offline extractor will not.
                body = body.replace(ref, ref.replace("-", " ").lower())

            if in_system:
                bookings[ref] = {
                    "passenger": passenger,
                    "travel_date": travel.isoformat(),
                    "fare": fare,
                    "delay_minutes": delay,
                    "compensated": compensated,
                }
            tickets.append({
                "id": tid,
                "created_at": created.isoformat(),
                "from": passenger,
                "body": body,
                "attachment": attachment,
            })
            labels[tid] = {"kind": kind, "expected": expected}

    for kind, n in [
        ("approve_50", 20), ("approve_25", 14), ("below_threshold", 10),
        ("no_attachment", 10), ("name_mismatch", 5), ("booking_not_found", 4),
        ("late_claim", 5), ("duplicate", 4), ("out_of_scope", 5), ("odd_reference", 3),
    ]:
        add(kind, n)

    order = list(range(len(tickets)))
    rng.shuffle(order)
    tickets = [tickets[i] for i in order]

    DATA.mkdir(exist_ok=True)
    with open(DATA / "tickets.jsonl", "w") as f:
        for t in tickets:
            f.write(json.dumps(t) + "\n")
    (DATA / "bookings.json").write_text(json.dumps(bookings, indent=2))
    (DATA / "labels.json").write_text(json.dumps(labels, indent=2))
    print(f"{len(tickets)} tickets, {len(bookings)} bookings written to {DATA}")


if __name__ == "__main__":
    main()
