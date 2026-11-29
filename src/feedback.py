"""Minimal local feedback storage without submitted question text."""

from __future__ import annotations

import csv
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

FEEDBACK_FIELDS = (
    "timestamp_utc",
    "anonymous_session_id",
    "category",
    "technical_metadata",
    "reason",
)
LEGACY_FEEDBACK_FIELDS = FEEDBACK_FIELDS[:-1]


def anonymous_session_id() -> str:
    return uuid.uuid4().hex


def record_feedback(
    path: Path,
    category: str,
    session_id: str,
    technical_metadata: str = "local-web",
    reason: str = "",
) -> None:
    if category not in {"helpful", "not_helpful", "report_issue"}:
        raise ValueError("Unsupported feedback category.")
    reason = reason.strip()
    if category != "helpful" and not reason:
        raise ValueError("A reason is required for this feedback category.")
    if len(reason) > 1000:
        raise ValueError("Feedback reason must be 1000 characters or fewer.")
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    if exists:
        _migrate_legacy_feedback_file(path)
    with path.open("a", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=FEEDBACK_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "anonymous_session_id": session_id,
                "category": category,
                "technical_metadata": technical_metadata[:100],
                "reason": reason,
            }
        )


def _migrate_legacy_feedback_file(path: Path) -> None:
    temporary_path: Path | None = None
    try:
        with path.open("r", newline="", encoding="utf-8") as source:
            reader = csv.DictReader(source)
            fields = tuple(reader.fieldnames or ())
            if fields == FEEDBACK_FIELDS:
                return
            if fields != LEGACY_FEEDBACK_FIELDS:
                raise ValueError("The local feedback file has an unsupported CSV schema.")
            with tempfile.NamedTemporaryFile(
                "w",
                newline="",
                encoding="utf-8",
                dir=path.parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                writer = csv.DictWriter(temporary, fieldnames=FEEDBACK_FIELDS)
                writer.writeheader()
                for row in reader:
                    row["reason"] = ""
                    writer.writerow(row)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def delete_feedback(path: Path) -> bool:
    if not path.exists():
        return False
    path.unlink()
    return True
