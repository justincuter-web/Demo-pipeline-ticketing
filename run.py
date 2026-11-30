"""Run the pipeline over every ticket and write the audit log.

    python run.py                        all branches off (shadow mode)
    python run.py --enable all           every branch on
    python run.py --enable request_document,reject_below_threshold
    python run.py --extractor claude     read tickets with a language model
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from pipeline.extractors import get_extractor
from pipeline.graph import build_pipeline
from pipeline.switches import load_switches
from pipeline.systems import MockBookingSystem, MockHelpdesk

OUT = Path(__file__).parent / "out"


def run(enable=(), extractor="rules", env=None):
    helpdesk, bookings, audit_log = MockHelpdesk(), MockBookingSystem(), []
    switches = load_switches(env=env, enable=enable)
    pipeline = build_pipeline(get_extractor(extractor), helpdesk, bookings, switches, audit_log)
    for ticket in helpdesk.tickets:
        pipeline.invoke({"ticket": ticket})
    return {"audit": audit_log, "helpdesk": helpdesk, "bookings": bookings, "switches": switches}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--enable", default="", help="comma-separated branches, or 'all'")
    parser.add_argument("--extractor", default="rules", choices=["rules", "claude"])
    args = parser.parse_args()
    enable = tuple(part for part in args.enable.split(",") if part)

    result = run(enable=enable, extractor=args.extractor)
    OUT.mkdir(exist_ok=True)
    with open(OUT / "audit.jsonl", "w") as f:
        for entry in result["audit"]:
            f.write(json.dumps(entry) + "\n")
    (OUT / "escalations.txt").write_text(
        "\n\n".join(item["diagnosis"] for item in result["helpdesk"].escalations)
    )

    print("Switches:", ", ".join(f"{k}={'on' if v else 'off'}" for k, v in result["switches"].items()))
    counts = Counter(entry["outcome"] for entry in result["audit"])
    for outcome, n in sorted(counts.items()):
        print(f"  {outcome:<24} {n}")
    print(f"Writes to booking system: {len(result['bookings'].writes)}")
    print(f"Audit log: {OUT / 'audit.jsonl'}")
    print(f"Diagnoses for operators: {OUT / 'escalations.txt'}")


if __name__ == "__main__":
    main()
