from gitscout.memory.store import Store


def test_record_seen_recent(tmp_path):
    s = Store(tmp_path / "t.db")
    s.record_recommendation("a/b", push_date="2026-05-29", score=0.8, reason="r")
    assert "a/b" in s.seen_repos()
    assert s.recent_recommendations(limit=5)[0]["repo"] == "a/b"


def test_feedback_consume(tmp_path):
    s = Store(tmp_path / "t.db")
    s.add_feedback("a/b", "up")
    pend = s.pending_feedback()
    assert pend[0]["repo"] == "a/b"
    s.consume_feedback([pend[0]["id"]])
    assert s.pending_feedback() == []


def test_sent_idempotency(tmp_path):
    s = Store(tmp_path / "t.db")
    assert not s.already_sent("2026-05-29")
    s.mark_sent("2026-05-29")
    assert s.already_sent("2026-05-29")
