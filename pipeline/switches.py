"""One switch per automated branch. Everything starts switched off.

A branch that is off still runs in shadow mode: the pipeline works out what
it would have done, writes it to the audit log, and hands the ticket to a
person. Turn a branch on only after its shadow results have been checked.

Set a switch with an environment variable, for example:
    SWITCH_REQUEST_DOCUMENT=on
"""
import os

BRANCHES = ("request_document", "reject_below_threshold", "approve_compensation")


def load_switches(env=None, enable=()):
    env = os.environ if env is None else env
    switches = {}
    for branch in BRANCHES:
        from_env = env.get(f"SWITCH_{branch.upper()}", "off").lower() == "on"
        switches[branch] = from_env or branch in enable or "all" in enable
    return switches
