"""A short explanation for the operator when a ticket is handed over.

The aim is ten seconds of reading: why it stopped, what was found, what to
do next. It explains; it does not decide and it does not write.
"""

NEXT_STEP = {
    "out_of_scope": "Not a delay claim. Route to the right team.",
    "no_booking_ref": "No readable booking reference in the message. Read the ticket and the receipt by hand.",
    "booking_not_found": "The reference is not in the booking system. Ask the customer to confirm it.",
    "document_mismatch": "The receipt does not match the booking (reference or passenger name). Check for a typo or a claim made for someone else.",
    "duplicate_claim": "This booking was already compensated. Confirm and decline.",
    "late_claim": "Claim made after the 30-day window. Decline, or approve as an exception.",
    "branch_off": "The automated branch is switched off. Check the proposed action and apply it by hand.",
}


def build(ticket, facts, decision, proposed=None):
    reason = decision["reason"]
    lines = [
        f"Ticket {ticket['id']} from {ticket['from']}",
        f"Stopped because: {reason}",
        f"Read from ticket: type={facts.get('request_type')}, "
        f"booking={facts.get('booking_ref')}, receipt={facts.get('receipt_ref')}, "
        f"name on receipt={facts.get('receipt_name')}",
    ]
    if proposed:
        lines.append(f"Proposed action (not executed): {proposed}")
    lines.append(f"Next step: {NEXT_STEP.get(reason, 'Review by hand.')}")
    return "\n".join(lines)
