"""Fixed reply texts. A person approves the wording once; code fills the blanks.

The model never writes to customers.
"""

REQUEST_DOCUMENT = (
    "Thank you for contacting Northline Rail. To process your delay claim we "
    "need a copy of your booking receipt. Please reply to this message with "
    "the receipt attached."
)

REJECT_BELOW_THRESHOLD = (
    "Thank you for your claim for booking {ref}. Our records show a delay of "
    "{delay} minutes. Compensation applies from 30 minutes, so this journey "
    "does not qualify."
)

APPROVE = (
    "Your delay claim for booking {ref} has been approved. A compensation of "
    "EUR {amount:.2f} ({percent}% of the fare) will be refunded to your "
    "original payment method."
)
