"""Reading the ticket: turn free text into a few facts.

Two interchangeable extractors:

- RuleBasedExtractor: regular expressions. No API key, fully offline,
  deterministic. It is the default so anyone can run the demo.
- ClaudeExtractor: a language model reads the ticket instead. Optional.

Either way the extractor only reads. It returns facts; it never decides
and never touches the booking system.
"""
import json
import os
import re

REF = re.compile(r"\bNL-\d{5}\b")
RECEIPT_REF = re.compile(r"Booking reference:\s*(NL-\d{5})")
RECEIPT_NAME = re.compile(r"Passenger:\s*(.+)")
CLAIM_WORDS = ("delay", "delayed", "late", "compensation")

EMPTY = {"request_type": "other", "booking_ref": None, "receipt_ref": None, "receipt_name": None}


class RuleBasedExtractor:
    name = "rule-based"

    def extract(self, ticket):
        body = ticket["body"]
        attachment = ticket.get("attachment") or ""
        facts = dict(EMPTY)
        if any(word in body.lower() for word in CLAIM_WORDS):
            facts["request_type"] = "delay_compensation"
        ref = REF.search(body)
        facts["booking_ref"] = ref.group(0) if ref else None
        receipt_ref = RECEIPT_REF.search(attachment)
        facts["receipt_ref"] = receipt_ref.group(1) if receipt_ref else None
        receipt_name = RECEIPT_NAME.search(attachment)
        facts["receipt_name"] = receipt_name.group(1).strip() if receipt_name else None
        return facts


PROMPT = """You read customer support tickets for a rail operator.
Return only a JSON object with these keys:
- request_type: "delay_compensation" or "other"
- booking_ref: the booking reference the customer wrote, normalised to the
  form NL-12345, or null if there is none
- receipt_ref: the booking reference printed on the attached receipt, or null
- receipt_name: the passenger name printed on the attached receipt, or null
Do not guess. Use null when a value is not present.

Ticket text:
{body}

Attached receipt:
{attachment}
"""


class ClaudeExtractor:
    """Optional. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""

    name = "claude"

    def __init__(self, model=None):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.environ.get("DEMO_MODEL", "claude-haiku-5-5")

    def extract(self, ticket):
        message = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            messages=[{
                "role": "user",
                "content": PROMPT.format(
                    body=ticket["body"],
                    attachment=ticket.get("attachment") or "(none)",
                ),
            }],
        )
        text = message.content[0].text
        try:
            data = json.loads(text[text.index("{"): text.rindex("}") + 1])
        except ValueError:
            # Unreadable answer: return nothing, so the rules escalate.
            return dict(EMPTY)
        return {key: data.get(key) for key in EMPTY} | {
            "request_type": data.get("request_type") or "other"
        }


def get_extractor(kind="rules"):
    return ClaudeExtractor() if kind == "claude" else RuleBasedExtractor()
