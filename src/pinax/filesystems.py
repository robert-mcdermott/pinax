# SPDX-License-Identifier: Apache-2.0
"""Filesystems taken out of use, and brought back: `pinax filesystem retire` and `pinax filesystem restore`.

A retired filesystem (`Filesystem.active` is false) leaves the home pages, reports, metrics, and alerts, and its scans
are no longer loaded. Nothing of it is deleted: whoever could open its folders still can, by their address, and what
labs were charged for it stays. Labs are charged for it until the start of the day it was retired (in UTC, as prices
start), and again from the start of the day it is brought back, if it is; so each time it was out of use is kept
(`Retirement`), not only whether it is now.
"""

from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from .costs import _audit, _not_closed, _starts, month_name
from .db import utcnow
from .models import ClosedMonth, Filesystem, Retirement, User


class FilesystemError(Exception):
    pass


class Retired:
    """When a filesystem was out of use."""

    def __init__(self, session: Session, filesystem_id: int):
        rows = session.scalars(select(Retirement).where(Retirement.filesystem_id == filesystem_id)
                               .order_by(Retirement.starts))
        self.spans = [(datetime.combine(r.starts, time.min), datetime.combine(r.ends, time.min) if r.ends else datetime.max)
                      for r in rows]

    def at(self, when: datetime) -> date | None:
        """The day it was retired, if it was out of use at `when`."""
        return next((a.date() for a, b in self.spans if a <= when < b), None)

    def changes(self) -> list[datetime]:
        return [t for span in self.spans for t in span]

    def throughout(self, start: datetime, end: datetime) -> bool:
        """Whether it was out of use for all of [start, end)."""
        return all(self.at(t) for t in (start, *(c for c in self.changes() if start < c < end)))

    def within(self, start: datetime, end: datetime) -> date | None:
        """The last day in [start, end) it was retired on, if any."""
        return max((a.date() for a, _ in self.spans if start <= a < end), default=None)


def retired_days(session: Session) -> dict[int, date]:
    """The filesystems out of use now, by ID, and the day each was retired."""
    return dict(session.execute(select(Retirement.filesystem_id, Retirement.starts).where(Retirement.ends.is_(None))).all())


def _latest(session: Session, fs: Filesystem) -> Retirement | None:
    return session.scalar(select(Retirement).where(Retirement.filesystem_id == fs.id)
                          .order_by(Retirement.starts.desc()).limit(1))


def _day(value, today: date) -> date:
    day = today if value is None else _starts(value)
    if day > today:
        raise FilesystemError(f"{day} has not come yet (it is {today} in UTC): do this on the day")
    return day


def retire(session: Session, actor: User | None, fs: Filesystem, on=None, *, now: datetime | None = None) -> date:
    """Take `fs` out of use from the start of a day (today, or one already past), and return that day."""
    day = _day(on, (now or utcnow()).date())
    last = _latest(session, fs)
    if last is not None and last.ends is None:
        raise FilesystemError(f"{fs.name} was already retired on {last.starts}")
    if last is not None and day < last.ends:
        raise FilesystemError(f"{fs.name} was out of use from {last.starts} until {last.ends}: choose that day or a later one")
    _not_closed(session, fs, day, None)
    session.add(Retirement(filesystem_id=fs.id, starts=day))
    fs.active = False
    _audit(session, actor, "filesystem.retired", f"Retired {fs.name}: not charged from {day}",
           {"filesystem": fs.slug, "day": day.isoformat()})
    session.flush()
    return day


def restore(session: Session, actor: User | None, fs: Filesystem, since=None, *, now: datetime | None = None) -> date:
    """Bring `fs` back into use from the start of a day (today, or one since it was retired; the day it was retired
    undoes that), and return that day. The days between are not charged."""
    last = _latest(session, fs)
    if last is None or last.ends is not None:
        raise FilesystemError(f"{fs.name} is not retired" if fs.active else
                              f"{fs.name} is out of use, but not since when: say so first, with "
                              f"`pinax filesystem retire {fs.slug} --on DAY`")
    day = _day(since, (now or utcnow()).date())
    if day < last.starts:
        raise FilesystemError(f"{fs.name} was in use until {last.starts}: choose that day or a later one")
    closed = session.scalar(select(ClosedMonth.month).where(ClosedMonth.month >= f"{day:%Y-%m}")
                            .order_by(ClosedMonth.month.desc()).limit(1))
    if closed is not None:
        raise FilesystemError(f"{month_name(closed)} is closed, so what is charged for {fs.name} in it cannot change: "
                              "choose a day after it, or reopen the month on Chargeback first")
    retired = last.starts
    if day == retired:
        session.delete(last)
    else:
        last.ends = day
    fs.active = True
    _audit(session, actor, "filesystem.restored", f"Brought {fs.name} back into use: charged again from {day}",
           {"filesystem": fs.slug, "day": day.isoformat(), "retired": retired.isoformat()})
    session.flush()
    return day


def out_of_use(session: Session, fs: Filesystem, taken: datetime) -> str | None:
    """Why a scan of `fs` taken at `taken` is not loaded, if it is one of when the filesystem was out of use: what
    was found then is an empty mount point as likely as not."""
    day = Retired(session, fs.id).at(taken)
    return None if day is None else (f"{fs.name} was retired on {day}, before the scan; if it is in use, bring it back with "
                                     f"`pinax filesystem restore {fs.slug}`, then ingest the scan")
