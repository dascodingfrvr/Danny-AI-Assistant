"""Daily schedule stored with SQLAlchemy in data/schedule.db."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "schedule.db"


class Base(DeclarativeBase):
    pass


class Event(Base):
    __tablename__ = "schedule_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    time: Mapped[str] = mapped_column(String(5))
    title: Mapped[str] = mapped_column(String(200))
    last_soon: Mapped[date | None]
    last_due: Mapped[date | None]


class DatedEvent(Base):
    __tablename__ = "dated_schedule_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    event_date: Mapped[date]
    time: Mapped[str] = mapped_column(String(5))
    last_morning_reminder: Mapped[date | None]
    last_evening_reminder: Mapped[date | None]


class ScheduleStore:
    def __init__(self, path: Path = DB_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{path}")
        Base.metadata.create_all(self.engine)
        self._import_json(Path.home() / "ducky_schedule.json")

    def _import_json(self, old: Path) -> None:
        if old.exists():
            for item in json.loads(old.read_text(encoding="utf-8")):
                self.add(item["time"], item["title"])
            old.replace(old.with_suffix(".imported"))

    def add(self, clock: str, title: str) -> None:
        clock = datetime.strptime(clock.strip(), "%H:%M").strftime("%H:%M")
        with Session(self.engine) as s, s.begin():
            s.add(Event(time=clock, title=title))

    def all(self) -> list[tuple[int, str, str]]:
        with Session(self.engine) as s:
            return [(e.id, e.time, e.title) for e in s.scalars(select(Event).order_by(Event.time))]

    def delete(self, event_id: int) -> None:
        with Session(self.engine) as s, s.begin():
            if event := s.get(Event, event_id):
                s.delete(event)

    def add_dated(self, title: str, event_date: date, clock: str) -> None:
        title = title.strip()
        if not title:
            raise ValueError("Event title cannot be empty.")
        if len(title) > 200:
            raise ValueError("Event title cannot exceed 200 characters.")

        clock = datetime.strptime(clock.strip(), "%H:%M").strftime("%H:%M")

        with Session(self.engine) as s, s.begin():
            s.add(
                DatedEvent(
                    title=title,
                    event_date=event_date,
                    time=clock,
                )
            )

    def all_dated(self) -> list[tuple[int, str, date, str]]:
        with Session(self.engine) as s:
            events = s.scalars(
                select(DatedEvent).order_by(
                    DatedEvent.event_date,
                    DatedEvent.time,
                )
            )
            return [(e.id, e.title, e.event_date, e.time) for e in events]

    def delete_dated(self, event_id: int) -> None:
        with Session(self.engine) as s, s.begin():
            if event := s.get(DatedEvent, event_id):
                s.delete(event)

    def dated_due(self, now: datetime) -> list[str]:
        """Return dated-event reminders once per morning/evening window."""
        messages = []

        with Session(self.engine) as s, s.begin():
            for event in s.scalars(select(DatedEvent)):
                if event.event_date < now.date():
                    continue

                if now.hour < 12:
                    if event.last_morning_reminder != now.date():
                        event.last_morning_reminder = now.date()
                        messages.append(
                            f"{event.title} is on "
                            f"{event.event_date.day} "
                            f"{event.event_date.strftime('%B')} "
                            f"at {event.time}."
                        )

                elif now.hour >= 18:
                    if event.last_evening_reminder != now.date():
                        event.last_evening_reminder = now.date()
                        messages.append(
                            f"{event.title} is on "
                            f"{event.event_date.day} "
                            f"{event.event_date.strftime('%B')} "
                            f"at {event.time}."
                        )

        return messages

    def due(self, now: datetime, before: int = 10, late: int = 60) -> list[str]:
        """Messages to show now. Each is returned once per day, even after a restart."""
        messages = []
        with Session(self.engine) as s, s.begin():
            for e in s.scalars(select(Event)):
                clock = datetime.strptime(e.time, "%H:%M").time()
                for offset in (-1, 0, 1):  # handles times around midnight
                    at = datetime.combine(now.date() + timedelta(days=offset), clock)
                    left = (at - now).total_seconds() / 60
                    if 0 < left <= before and e.last_soon != at.date():
                        e.last_soon = at.date()
                        messages.append(f"{e.title} is at {e.time}, coming up soon!")
                    elif -late <= left <= 0 and e.last_due != at.date():
                        e.last_due = at.date()
                        messages.append(f"It's time for {e.title} ({e.time})!")
        return messages
