import csv

import pytest

from src.feedback import FEEDBACK_FIELDS, record_feedback


def test_feedback_does_not_store_question_text(tmp_path) -> None:
    path = tmp_path / "feedback.csv"
    record_feedback(path, "helpful", "random-session-id")

    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert len(rows) == 1
    assert rows[0]["category"] == "helpful"
    assert rows[0]["reason"] == ""
    assert "question" not in rows[0]


@pytest.mark.parametrize("category", ["not_helpful", "report_issue"])
def test_feedback_stores_required_reason_locally(tmp_path, category) -> None:
    path = tmp_path / "feedback.csv"
    record_feedback(path, category, "anonymous-session", reason="The answer was unclear.")

    row = next(csv.DictReader(path.open(encoding="utf-8")))
    assert row["category"] == category
    assert row["reason"] == "The answer was unclear."


def test_feedback_migrates_legacy_csv_without_losing_rows(tmp_path) -> None:
    path = tmp_path / "feedback.csv"
    path.write_text(
        "timestamp_utc,anonymous_session_id,category,technical_metadata\n"
        "2026-01-01T00:00:00+00:00,session-1,helpful,local-web\n",
        encoding="utf-8",
    )

    record_feedback(path, "not_helpful", "session-2", reason="Too vague.")

    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        assert tuple(reader.fieldnames) == FEEDBACK_FIELDS
        rows = list(reader)
    assert rows[0]["anonymous_session_id"] == "session-1"
    assert rows[0]["reason"] == ""
    assert rows[1]["reason"] == "Too vague."


def test_feedback_requires_reason_and_limits_reason_length(tmp_path) -> None:
    path = tmp_path / "feedback.csv"

    with pytest.raises(ValueError, match="reason is required"):
        record_feedback(path, "not_helpful", "session-1")
    with pytest.raises(ValueError, match="1000 characters or fewer"):
        record_feedback(path, "report_issue", "session-1", reason="x" * 1001)
