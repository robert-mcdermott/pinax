# SPDX-License-Identifier: Apache-2.0
"""Folders a scan could not read, and what is known of them from the scans before.

A folder the scanner may not open (its permissions changed, or the storage gave an error) is in the scan with an
error and nothing in it; what is in one it may list but not look into is in the scan's errors only. The data has not
gone, so it must not look deleted: to a bill, which would charge the lab nothing for it, or to a cleanup plan, which
would say the space was freed. At ingest, each such folder is looked up in the scans before, and what was last known
of it, beyond what this scan counted in it, is recorded:

- by folder (`unread_folder`), so that the scans after this one know it too, for as long as it cannot be read, even
  once the last index that has it is deleted;
- added up for each top-level folder (`folder_stat.unread_bytes`), for charges, and for each marked folder
  (`marked_folder_stat.unread_bytes`), for cleanup plans and tags (marks.py).

The totals of the scan itself stay what it counted: lower bounds, as reports say. Nothing is known of a folder no
scan has read. One the scan was told not to enter (a mount point) is a choice, not a failure, and is left out, as is
one deleted while the scan ran.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from .index import SnapshotIndex, folders_above
from .models import Snapshot, SnapshotStatus, UnreadFolder


@dataclass(frozen=True)
class Unread:
    path: str
    bytes: int  # last known of it, beyond what this scan counted in it; 0 if no scan has read it
    seen_at: datetime | None  # the scan that is known from


def find(session: Session, snap: Snapshot, idx: SnapshotIndex) -> list[Unread]:
    """The outermost folders (and files) `snap` could not read, each with what the scans before it knew."""
    from .snapshots import indexes

    rows = idx.unread()
    if not rows:
        return []
    known: dict[str, tuple[int, datetime]] = {}
    left = {path for path, _ in rows}
    for s in session.scalars(select(Snapshot).where(Snapshot.filesystem_id == snap.filesystem_id,
                                                    Snapshot.status == SnapshotStatus.READY,
                                                    Snapshot.started_at < snap.started_at)
                             .order_by(Snapshot.started_at.desc())):
        if not left:
            break
        if not s.index_dir or not (Path(s.index_dir) / "index.duckdb").exists():
            continue
        was = indexes.get(s)
        recorded = {r.path: r for r in session.scalars(select(UnreadFolder).where(UnreadFolder.snapshot_id == s.id))}
        inside = by_folder(Unread(r.path, r.bytes, r.seen_at) for r in recorded.values())
        failed = {path for path, _ in was.unread()}
        sizes = {path: node["bytes"] for path, node in was.nodes(sorted(left)).items()}
        # Files too, but not those directly in the root, which are in no folder and charged to no one.
        if files := sorted(p for p in left - sizes.keys() if "/" in p.removeprefix(idx.prefix)):
            sizes |= was.file_sizes(files)
        for path in sorted(left):
            record = recorded.get(path)
            if record is None and not failed.isdisjoint([path, *folders_above(path)]):
                continue  # that scan could not read it either: an earlier one may have
            left.discard(path)
            if path in sizes or record is not None:  # else it was not there: new, and nothing is known of it
                known[path] = (sizes.get(path, 0) + inside.get(path, 0), record.seen_at if record else s.started_at)
    out = []
    for path, counted in rows:
        size, seen_at = known.get(path, (0, None))
        out.append(Unread(path, max(0, size - counted), seen_at))
    return out


def record(session: Session, snap: Snapshot, unread: list[Unread]) -> None:
    """Keep what is known of the folders `snap` could not read, in place of any kept for it before."""
    session.execute(delete(UnreadFolder).where(UnreadFolder.snapshot_id == snap.id))
    session.add_all([UnreadFolder(snapshot_id=snap.id, path=u.path, bytes=u.bytes, seen_at=u.seen_at)
                     for u in unread if u.bytes])


def by_folder(unread: Iterable[Unread]) -> dict[str, int]:
    """What is known of unread folders, added up for each of them and each folder around them."""
    out: dict[str, int] = defaultdict(int)
    for u in unread:
        for path in (u.path, *folders_above(u.path)):
            out[path] += u.bytes
    return dict(out)


def within(session: Session, snap: Snapshot, path: str) -> int:
    """What is known of the folders `snap` could not read, at or below `path`."""
    return int(session.scalar(select(func.sum(UnreadFolder.bytes)).where(
        UnreadFolder.snapshot_id == snap.id,
        or_(UnreadFolder.path == path, UnreadFolder.path.startswith(path.rstrip("/") + "/", autoescape=True)))) or 0)
