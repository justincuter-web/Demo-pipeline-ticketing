"""The pipeline as a LangGraph state graph.

    extract -> verify -> decide -> act ------> audit
                                \\-> escalate -/

extract   the extractor reads the ticket (the only step a model can do)
verify    look up the booking in the source-of-truth system
decide    apply policy in plain code (rules.py)
act       reply and, for approvals, write to the booking system
escalate  hand over to a person with a short diagnosis
audit     record every ticket, whatever happened
"""
from datetime import date
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from . import diagnosis, replies
from .rules import decide, outcome_label


class State(TypedDict, total=False):
    ticket: dict
    facts: dict
    booking: Optional[dict]
    decision: dict
    proposed: str      # what the rules chose
    outcome: str       # what actually happened
    executed: bool
    audit: dict


def build_pipeline(extractor, helpdesk, bookings, switches, audit_log):
    def extract(state):
        return {"facts": extractor.extract(state["ticket"])}

    def verify(state):
        ref = state["facts"].get("booking_ref")
        return {"booking": bookings.get(ref) if ref else None}

    def decide_node(state):
        ticket = state["ticket"]
        decision = decide(
            state["facts"],
            state["booking"],
            has_attachment=bool(ticket.get("attachment")),
            created_at=date.fromisoformat(ticket["created_at"]),
        )
        return {"decision": decision, "proposed": outcome_label(decision)}

    def route(state):
        action = state["decision"]["action"]
        if action == "escalate":
            return "escalate"
        return "act" if switches.get(action) else "escalate"

    def act(state):
        ticket, decision = state["ticket"], state["decision"]
        ref = state["facts"]["booking_ref"]
        action = decision["action"]
        if action == "request_document":
            helpdesk.reply(ticket["id"], replies.REQUEST_DOCUMENT)
        elif action == "reject_below_threshold":
            delay = state["booking"]["delay_minutes"]
            helpdesk.reply(ticket["id"], replies.REJECT_BELOW_THRESHOLD.format(ref=ref, delay=delay))
        elif action == "approve_compensation":
            amount = bookings.add_compensation(ref, decision["percent"])
            helpdesk.reply(
                ticket["id"],
                replies.APPROVE.format(ref=ref, amount=amount, percent=decision["percent"]),
            )
        return {"outcome": state["proposed"], "executed": True}

    def escalate(state):
        decision = state["decision"]
        shadow = decision["action"] != "escalate"  # a real action, but its branch is off
        shown = dict(decision, reason="branch_off") if shadow else decision
        text = diagnosis.build(
            state["ticket"], state["facts"], shown,
            proposed=state["proposed"] if shadow else None,
        )
        helpdesk.escalate(state["ticket"]["id"], text)
        return {"outcome": "escalate", "executed": False}

    def audit(state):
        entry = {
            "ticket_id": state["ticket"]["id"],
            "facts": state["facts"],
            "reason": state["decision"]["reason"],
            "proposed": state["proposed"],
            "outcome": state["outcome"],
            "executed": state["executed"],
        }
        audit_log.append(entry)
        return {"audit": entry}

    graph = StateGraph(State)
    graph.add_node("extract", extract)
    graph.add_node("verify", verify)
    graph.add_node("decide", decide_node)
    graph.add_node("act", act)
    graph.add_node("escalate", escalate)
    graph.add_node("audit", audit)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "verify")
    graph.add_edge("verify", "decide")
    graph.add_conditional_edges("decide", route, {"act": "act", "escalate": "escalate"})
    graph.add_edge("act", "audit")
    graph.add_edge("escalate", "audit")
    graph.add_edge("audit", END)
    return graph.compile()
