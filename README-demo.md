# Ticket pipeline demo: the model reads, code acts

A small, runnable version of a pattern I use in production: support tickets are read automatically, checked against a source-of-truth system, decided by plain code, and closed without an operator when it is safe to do so.

Everything here is synthetic. The company (Northline Rail), the tickets, the receipts and the bookings are invented. The production system that inspired it belongs to a client and is described separately in the [case study](https://github.com/justincuter-web/fitup-ai-case-study).

## The scenario

Passengers write to the help desk asking for compensation for a delayed train. Policy:

- Delay of 60 minutes or more: 50% of the fare.
- Delay of 30-59 minutes: 25% of the fare.
- Under 30 minutes: no compensation.
- A booking receipt must be attached, and it must match the booking.
- Claims are accepted for 30 days after travel, once per booking.

Anything outside these rules goes to a person.

## Results

Run on 80 synthetic tickets (`python evaluate.py`):

| | |
|---|---|
| Closed automatically, all branches on | 54 / 80 |
| Correct among those | 54 / 54 |
| Wrong automatic actions | **0** |
| Handed to a person | 26 / 80 |
| Rightly handed over | 23 / 26 |
| Proposals matching the expected outcome in shadow mode | 77 / 80 |

The 3 tickets handed over unnecessarily have the booking reference written in an unusual form (`nl 12345` instead of `NL-12345`). The offline extractor does not recognise it, so the rules stop and a person takes over. That is the intended failure mode: a missed saving, never a wrong refund. A language-model extractor (`--extractor claude`) is built to read those cases too.

## Five tickets from the dataset

Real entries from [`data/tickets.jsonl`](data/tickets.jsonl) and what the pipeline did with them, with every branch switched on.

**T-001: approved automatically**

> *My journey on 2026-10-24 arrived very late. Please process the delay compensation for booking NL-29772.*
> Attached: receipt NL-29772, passenger Irene Rossi, fare EUR 18.50

The booking system records a 72-minute delay, so the 50% tier applies. Reply sent:

> *Your delay claim for booking NL-29772 has been approved. A compensation of EUR 9.25 (50% of the fare) will be refunded to your original payment method.*

**T-035: rejected automatically, despite what the customer says**

> *My journey on 2026-11-06 arrived very late. Please process the delay compensation for booking NL-69267.*

The customer says "very late"; the booking system says 24 minutes. The system wins:

> *Thank you for your claim for booking NL-69267. Our records show a delay of 24 minutes. Compensation applies from 30 minutes, so this journey does not qualify.*

**T-045: receipt missing, asked for automatically**

> *Hello, my train on 2026-11-13 was delayed and I would like compensation. Booking NL-21608.*
> No attachment.

> *Thank you for contacting Northline Rail. To process your delay claim we need a copy of your booking receipt. Please reply to this message with the receipt attached.*

**T-055: receipt in someone else's name, handed to a person**

> *The service on 2026-11-05 was late again. I am claiming compensation under your delay policy, booking NL-76156.*
> Attached: receipt NL-76156, passenger "Anna Moreau-Other". The booking belongs to Anna Novak.

Nothing is executed. The operator receives:

```
Ticket T-055 from Anna Novak
Stopped because: document_mismatch
Read from ticket: type=delay_compensation, booking=NL-76156, receipt=NL-76156, name on receipt=Anna Moreau-Other
Next step: The receipt does not match the booking (reference or passenger name). Check for a typo or a claim made for someone else.
```

**T-078: a case the offline extractor misses**

> *Requesting compensation for a delayed train. Reference nl 64248, travel date 2026-11-02. Receipt attached.*

The reference is written `nl 64248` instead of `NL-64248`. The rule-based extractor does not recognise it, so the ticket goes to a person even though it could have been approved. A missed saving, not a wrong refund. This is the kind of ticket where a language-model extractor earns its cost.

## How it works

```mermaid
flowchart LR
    A[Ticket] --> B[extract]
    B --> C[verify]
    C --> D[decide]
    D -->|branch on| E[act]
    D -->|unusual case or branch off| F[escalate with diagnosis]
    E --> G[audit]
    F --> G
```

| Step | What it does | Can it change data? |
|---|---|---|
| `extract` | Reads the ticket and receipt into four facts | No |
| `verify` | Looks up the booking in the booking system | No |
| `decide` | Applies policy in plain code | No |
| `act` | Replies with a fixed text; for approvals, records the refund | Yes |
| `escalate` | Hands the ticket to a person with a short diagnosis | No |
| `audit` | Logs every ticket, whatever happened | No |

## Design choices

**The model only reads.** The extractor turns free text into facts. It never decides and never writes. The delay used for compensation comes from the booking system, not from what the customer says.

**Policy is code.** `pipeline/rules.py` is a pure function with unit tests. Changing a rule means changing code that a person reviews, not a prompt.

**Every branch starts switched off.** With all switches off the pipeline runs in shadow mode: it works out what it would do, writes it to the audit log and hands every ticket to a person. A branch is turned on only after its shadow results have been checked.

**Fixed reply texts.** Customers receive wording approved once by a person, with the numbers filled in by code.

**Handover with a diagnosis.** Each escalated ticket comes with a few lines an operator can read in ten seconds:

```
Ticket T-065 from Anna Moreau
Stopped because: late_claim
Read from ticket: type=delay_compensation, booking=NL-71989, receipt=NL-71989, name on receipt=Anna Moreau
Next step: Claim made after the 30-day window. Decline, or approve as an exception.
```

## Run it

```bash
pip install -r requirements.txt

python run.py                      # shadow mode: nothing is executed
python run.py --enable request_document
python run.py --enable all
python evaluate.py                 # the numbers above
python -m pytest -q                # 12 tests
```

Switches can also be set with environment variables, for example `SWITCH_REQUEST_DOCUMENT=on`.

Outputs go to `out/`: `audit.jsonl` (one line per ticket) and `escalations.txt` (the diagnoses).

### Optional: read tickets with Claude

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...
python evaluate.py --extractor claude
```

The rest of the pipeline is unchanged: the model output goes through the same rules. If it returns something unreadable, the ticket is escalated.

## Project layout

```
data/               synthetic tickets, bookings and expected outcomes
generate_data.py    rebuilds data/ (fixed seed)
pipeline/
  extractors.py     rule-based and Claude extractors
  rules.py          company policy
  graph.py          the LangGraph pipeline
  switches.py       one switch per branch, all off by default
  replies.py        approved reply texts
  diagnosis.py      handover notes for operators
  systems.py        mock help desk and booking system
run.py              run the pipeline
evaluate.py         measure it
tests/
```

## Contact

Justin Cuter · justin.cuter@gmail.com
