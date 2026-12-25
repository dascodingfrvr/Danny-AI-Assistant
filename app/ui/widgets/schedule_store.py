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
