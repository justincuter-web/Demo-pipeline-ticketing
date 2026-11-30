from evaluate import score
from run import run


def test_shadow_mode_changes_nothing():
    result = run(enable=(), env={})
    assert result["bookings"].writes == []
    assert result["helpdesk"].replies == []
    assert len(result["helpdesk"].escalations) == len(result["audit"])


def test_no_wrong_automatic_action():
    stats = score(run(enable=("all",), env={})["audit"])
    assert stats["auto_wrong"] == 0
    assert stats["auto_closed"] > 0


def test_every_ticket_is_audited():
    result = run(enable=("all",), env={})
    assert len(result["audit"]) == len(result["helpdesk"].tickets)


def test_only_approvals_write_to_the_booking_system():
    result = run(enable=("all",), env={})
    approvals = [e for e in result["audit"] if e["executed"] and e["outcome"].startswith("approve")]
    assert len(result["bookings"].writes) == len(approvals)
