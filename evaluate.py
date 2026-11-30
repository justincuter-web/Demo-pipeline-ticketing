"""Measure the pipeline against the expected outcome of every ticket.

The number that matters most is "wrong automatic actions": a ticket the
pipeline closed on its own with the wrong result. It must be zero. A ticket
handed to a person that could have been automated is a missed saving, not
an error.

    python evaluate.py
    python evaluate.py --extractor claude
"""
import argparse
import json
from pathlib import Path

from run import run

LABELS = json.loads((Path(__file__).parent / "data" / "labels.json").read_text())


def score(audit):
    total = len(audit)
    stats = {"total": total, "auto_closed": 0, "auto_correct": 0, "auto_wrong": 0,
             "escalated": 0, "escalated_correct": 0, "missed_automation": 0,
             "proposal_agrees": 0, "missed": [], "wrong": []}
    for entry in audit:
        expected = LABELS[entry["ticket_id"]]["expected"]
        if entry["proposed"] == expected:
            stats["proposal_agrees"] += 1
        if entry["executed"]:
            stats["auto_closed"] += 1
            if entry["outcome"] == expected:
                stats["auto_correct"] += 1
            else:
                stats["auto_wrong"] += 1
                stats["wrong"].append(entry["ticket_id"])
        else:
            stats["escalated"] += 1
            if expected == "escalate":
                stats["escalated_correct"] += 1
            else:
                stats["missed_automation"] += 1
                stats["missed"].append((entry["ticket_id"], entry["reason"]))
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extractor", default="rules", choices=["rules", "claude"])
    args = parser.parse_args()

    shadow = score(run(enable=(), extractor=args.extractor, env={})["audit"])
    live = score(run(enable=("all",), extractor=args.extractor, env={})["audit"])
    total = live["total"]

    print(f"Extractor: {args.extractor}   Tickets: {total}\n")
    print("1) Shadow mode (all branches off)")
    print(f"   closed automatically        {shadow['auto_closed']}/{total}")
    print(f"   proposals matching a human  {shadow['proposal_agrees']}/{total}\n")
    print("2) All branches on")
    print(f"   closed automatically        {live['auto_closed']}/{total}")
    print(f"   of which correct            {live['auto_correct']}/{live['auto_closed']}")
    print(f"   wrong automatic actions     {live['auto_wrong']}")
    print(f"   handed to a person          {live['escalated']}/{total}")
    print(f"   of which rightly so         {live['escalated_correct']}/{live['escalated']}")
    print(f"   missed automation           {live['missed_automation']}")
    for ticket_id, reason in live["missed"]:
        print(f"      {ticket_id}: {reason} ({LABELS[ticket_id]['kind']})")
    if live["wrong"]:
        print("   WRONG:", ", ".join(live["wrong"]))


if __name__ == "__main__":
    main()
