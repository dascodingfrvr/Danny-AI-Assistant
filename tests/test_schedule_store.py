from datetime import datetime
from pathlib import Path

import pytest

from app.ui.widgets.schedule_store import ScheduleStore


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScheduleStore:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return ScheduleStore(tmp_path / "schedule.db")


def test_add_and_list_events(store: ScheduleStore) -> None:
    store.add("09:30", "Team meeting")
    store.add("14:00", "Project review")

    events = store.all()

    assert [(time, title) for _, time, title in events] == [
        ("09:30", "Team meeting"),
        ("14:00", "Project review"),
    ]


def test_add_normalizes_time(store: ScheduleStore) -> None:
    store.add(" 9:30 ", "Team meeting")

    assert store.all()[0][1:] == ("09:30", "Team meeting")


def test_delete_event(store: ScheduleStore) -> None:
    store.add("09:30", "Team meeting")
    event_id = store.all()[0][0]

    store.delete(event_id)

    assert store.all() == []


def test_delete_missing_event_is_safe(store: ScheduleStore) -> None:
    store.delete(999)

    assert store.all() == []


def test_invalid_time_is_rejected(store: ScheduleStore) -> None:
    with pytest.raises(ValueError):
        store.add("25:90", "Invalid event")


def test_soon_reminder_is_returned_once(store: ScheduleStore) -> None:
    store.add("10:10", "Team meeting")
    now = datetime(2026, 12, 25, 10, 0)

    messages = store.due(now)

    assert messages == ["Team meeting is at 10:10, coming up soon!"]
    assert store.due(now) == []


def test_due_reminder_is_returned_once(store: ScheduleStore) -> None:
    store.add("10:00", "Team meeting")
    now = datetime(2026, 12, 25, 10, 0)

    messages = store.due(now)

    assert messages == ["It's time for Team meeting (10:00)!"]
    assert store.due(now) == []


def test_reminder_state_survives_store_restart(tmp_path: Path) -> None:
    path = tmp_path / "schedule.db"
    first = ScheduleStore(path)
    first.add("10:10", "Team meeting")

    now = datetime(2026, 12, 25, 10, 0)
    assert len(first.due(now)) == 1
    first.engine.dispose()

    second = ScheduleStore(path)

    assert second.due(now) == []
    second.engine.dispose()


def test_reminder_handles_midnight(store: ScheduleStore) -> None:
    store.add("00:05", "Midnight task")
    now = datetime(2026, 12, 25, 23, 55)

    assert store.due(now) == ["Midnight task is at 00:05, coming up soon!"]
