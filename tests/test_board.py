from datetime import date

import pytest

from ecobite.feedback import Board, summary


def test_weekly_summary_and_persistence(tmp_path):
    path = tmp_path / "ideas.sqlite3"
    board = Board(path)
    key = board.submit("Rice bowl", "Less sauce", date(2026, 12, 7))
    board.submit("rice  Bowl", "", date(2026, 12, 13))
    board.submit("Lentils", "", date(2026, 12, 14))
    board.update(key, "Reviewing")
    week = Board(path).week(date(2026, 12, 9))
    assert len(week) == 2
    assert summary(week).iloc[0].Requests == 2
    assert week[week.id == key].iloc[0].status == "Reviewing"
    assert len(board.week(date(2026, 12, 14))) == 1
    assert summary(board.week(date(2026, 11, 30))).empty


def test_reject_invalid_feedback(tmp_path):
    board = Board(tmp_path / "test.db")
    for name, note in [("", ""), ("Rice", "x" * 201), ("=x", ""), ("Soup", "@formula")]:
        with pytest.raises(ValueError):
            board.submit(name, note)
    with pytest.raises(ValueError):
        board.update(1, "Unknown")
    with pytest.raises(ValueError):
        board.update(999, "Planned")
