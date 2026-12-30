# SPDX-License-Identifier: Apache-2.0
"""Folders a scan could not read: their data has not gone, so what was last known of it is still charged, still counts
in the lab's size, and does not finish a cleanup plan, and Pinax says so; what the scan did read is taken as it is."""

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from zlib import crc32

import pytest
from conftest import ROOT, login
from scanfix import write_scan
from sqlalchemy import select

from pinax.index import folders_above

TB = 10**12
DENIED = "open: EACCES"
FILES = [
    {"path": "alpha_lab/runs/2024/a.bam", "size": 40 * TB, "age_days": 900},
    {"path": "alpha_lab/runs/2025/b.bam", "size": 30 * TB, "age_days": 300},
    {"path": "alpha_lab/notes/n.txt", "size": 10 * TB, "age_days": 10},
    {"path": "beta_lab/x.tif", "size": 5 * TB, "age_days": 50},
    {"path": "orphans/o.dat", "size": 2 * TB, "age_days": 50},
]


def _without(*folders: str) -> list[dict]:
    return [f for f in FILES if not f["path"].startswith(tuple(d + "/" for d in folders))]


@pytest.fixture
def ingest(env, tmp_path):
    """`ingest(day, files, unreadable)`: a scan of Fast on a day ('2026-01-01'), some folders unreadable (listed by
    their parent, with nothing in them). Fast costs $1 a TB; the Alpha Lab owns alpha_lab and Ada is its PI."""
    from pinax import costs
    from pinax.db import session_scope
    from pinax.models import Filesystem, Lab, LabFolder, LabMembership, User
    from pinax.snapshots import ingest_scan

    with session_scope() as s:
        fs = Filesystem(slug="fast", name="Fast", root=ROOT)
        alpha, beta = Lab(slug="alpha", name="Alpha Lab"), Lab(slug="beta", name="Beta Lab")
        ada = User(username="ada", display_name="Ada", email="ada@example.org")
        s.add_all([fs, alpha, beta, ada, User(username="ivy", display_name="Ivy", email="ivy@example.org", is_admin=True)])
        s.flush()
        s.add_all([LabFolder(lab_id=alpha.id, filesystem_id=fs.id, path="alpha_lab"),
                   LabFolder(lab_id=beta.id, filesystem_id=fs.id, path="beta_lab"),
                   LabMembership(user_id=ada.id, lab_id=alpha.id, role="pi")])
        costs.add_price(s, None, fs, "2025-01-01", "1", "TB")

    def go(day: str, files: list[dict], unreadable: tuple[str, ...] = (), empty: tuple[str, ...] = (), **kw) -> int:
        out = tmp_path / f"scan-{day}"
        # A folder keeps its inode from scan to scan (by default they are numbered as they come, so one deleted
        # would seem to have moved to another's place).
        folders = [*unreadable, *empty, *(f["path"].rsplit("/", 1)[0] for f in [*FILES, *files])]
        kw["inodes"] = {d: 1000 + crc32(d.encode()) for f in folders for d in [f, *folders_above(f), f.split("/")[0]]}
        write_scan(out, ROOT, files, started=datetime.fromisoformat(day).replace(tzinfo=UTC),
                   errors={d: DENIED for d in unreadable}, dirs_only=[d for d in (*unreadable, *empty) if d], **kw)
        with session_scope() as s:
            return ingest_scan(s, out, progress=lambda m: None).id

    return go


@pytest.fixture
def client(ingest):
    from fastapi.testclient import TestClient

    from pinax.main import app

    with TestClient(app) as c:
        yield c


def _bill(month: str, lab: str = "alpha", now=datetime(2027, 1, 1)) -> dict:
    from pinax.charges import monthly_charges
    from pinax.db import session_scope

    with session_scope() as s:
        out = monthly_charges(s, month, now=now)
    return next((r for r in out["labs"] if r["lab"]["slug"] == lab), None)


def _line(month: str, lab: str = "alpha") -> dict:
    (line,) = _bill(month, lab)["filesystems"]
    return line


# ---------- Charges ----------

def test_an_unreadable_lab_folder_is_charged_at_its_last_known_size(ingest):
    ingest("2026-01-01", FILES)
    ingest("2026-02-01", _without("alpha_lab"), ("alpha_lab",))
    assert _line("2026-01")["charge"] == "80.00" and _line("2026-01")["unread"] == 0
    feb = _line("2026-02")
    assert feb["charge"] == "80.00" and feb["size"] == feb["unread"] == 80 * TB
    assert _line("2026-02", "beta")["charge"] == "5.00" and _line("2026-02", "beta")["unread"] == 0


def test_it_is_kept_for_as_long_as_the_folder_cannot_be_read(ingest, monkeypatch):
    """Scan after scan, past the last index in which it was read, until a scan reads it again."""
    from pinax import config

    monkeypatch.setenv("PINAX_KEEP_SNAPSHOTS", "1")
    config.get_settings.cache_clear()
    ingest("2026-01-01", FILES)
    for month in (2, 3, 4):
        ingest(f"2026-{month:02d}-01", _without("alpha_lab"), ("alpha_lab",))
        assert _line(f"2026-{month:02d}")["charge"] == "80.00", month
    ingest("2026-05-01", _without("alpha_lab/runs/2024"))  # readable again, and 40 TB had been deleted
    assert _line("2026-05")["charge"] == "40.00" and _line("2026-05")["unread"] == 0


def test_only_what_is_in_the_unreadable_folder_is_kept(ingest):
    """Deeper down, with other data deleted in the same scan: the deletion counts, the unreadable folder stays."""
    ingest("2026-01-01", FILES)
    ingest("2026-02-01", _without("alpha_lab/runs/2024", "alpha_lab/notes"), ("alpha_lab/runs/2024",))
    feb = _line("2026-02")
    assert (feb["size"], feb["unread"], feb["charge"]) == (70 * TB, 40 * TB, "70.00")
    # The folder around it becomes unreadable too: what is known of both is kept, once.
    ingest("2026-03-01", _without("alpha_lab/runs", "alpha_lab/notes"), ("alpha_lab/runs",))
    mar = _line("2026-03")
    assert (mar["size"], mar["unread"], mar["charge"]) == (70 * TB, 70 * TB, "70.00")


def test_a_folder_deleted_or_never_read_is_not_charged(ingest):
    ingest("2026-01-01", _without("alpha_lab/runs/2024"), ("alpha_lab/runs/2024",))  # never read: nothing is known
    assert _line("2026-01")["charge"] == "40.00" and _line("2026-01")["unread"] == 0
    ingest("2026-02-01", _without("alpha_lab/runs"), ("alpha_lab/runs",))
    assert _line("2026-02")["charge"] == "40.00"
    ingest("2026-03-01", _without("alpha_lab/runs"))  # gone from a folder that could be read: deleted
    assert _line("2026-03")["charge"] == "10.00" and _line("2026-03")["unread"] == 0
    ingest("2026-04-01", _without("alpha_lab/runs"), ("alpha_lab/runs",))  # a new folder of that name
    assert _line("2026-04")["charge"] == "10.00"


def test_a_folder_found_unreadable_inside_one_that_was(ingest):
    """The lab's folder was unreadable, and now only one inside it is: its size comes from the scan before."""
    ingest("2026-01-01", FILES)
    ingest("2026-02-01", _without("alpha_lab"), ("alpha_lab",))
    ingest("2026-03-01", _without("alpha_lab/runs/2024"), ("alpha_lab/runs/2024",))
    mar = _line("2026-03")
    assert (mar["size"], mar["unread"]) == (80 * TB, 40 * TB)


def test_folders_listed_but_not_looked_at(ingest):
    """On Linux, a folder with read permission and not execute lists its entries and says nothing of them: they are in
    the scan's errors, and the folder has no error of its own. All of it is kept, a top-level folder included."""
    ingest("2026-01-01", FILES)
    runs = _without("alpha_lab/runs")
    ingest("2026-02-01", runs, not_statted=["alpha_lab/runs/2024", "alpha_lab/runs/2025"], empty=("alpha_lab/runs",))
    assert (_line("2026-02")["size"], _line("2026-02")["unread"]) == (80 * TB, 70 * TB)
    ingest("2026-03-01", _without("alpha_lab"), not_statted=["alpha_lab"])  # the root itself, for this one folder
    assert (_line("2026-03")["size"], _line("2026-03")["unread"]) == (80 * TB, 80 * TB)
    assert _line("2026-03", "beta")["charge"] == "5.00"
    ingest("2026-04-01", FILES)
    assert (_line("2026-04")["size"], _line("2026-04")["unread"]) == (80 * TB, 0)


def test_a_file_that_could_not_be_looked_at(ingest):
    """One failing file is kept at its size; what was deleted beside it still counts as deleted."""
    more = [*FILES, {"path": "alpha_lab/runs/2024/c.bam", "size": 6 * TB, "age_days": 900}]
    ingest("2026-01-01", more)
    ingest("2026-02-01", [f for f in more if "2024/a" not in f["path"] and "2025/" not in f["path"]],
           not_statted=["alpha_lab/runs/2024/a.bam"])
    feb = _line("2026-02")
    assert (feb["size"], feb["unread"]) == (56 * TB, 40 * TB)  # 6 and 10 counted, 40 known; 30 deleted


def test_mount_points_not_entered_are_not_kept(ingest):
    """A mount point the scan was told not to enter is not a folder it failed to read."""
    ingest("2026-01-01", FILES)
    ingest("2026-02-01", _without("alpha_lab/runs"), mounts={"alpha_lab/runs"})
    assert _line("2026-02")["unread"] == 0


def test_building_an_index_again_keeps_what_was_known(ingest):
    from pinax.db import session_scope
    from pinax.models import Snapshot, UnreadFolder
    from pinax.snapshots import rebuild_snapshot

    ingest("2026-01-01", FILES)
    second = ingest("2026-02-01", _without("alpha_lab/runs"), ("alpha_lab/runs",))
    with session_scope() as s:
        rebuild_snapshot(s, s.get(Snapshot, second), progress=lambda m: None)
    with session_scope() as s:
        (row,) = s.scalars(select(UnreadFolder))
        assert (row.snapshot_id, row.path, row.bytes, row.seen_at) == (second, f"{ROOT}/alpha_lab/runs", 70 * TB,
                                                                     datetime(2026, 1, 1))
    assert _line("2026-02")["charge"] == "80.00"


def test_a_scan_that_could_not_read_the_root_is_refused(ingest):
    """It has no folder in it at all, so every lab would be charged nothing."""
    from pinax.db import session_scope
    from pinax.ingest.build import BuildError
    from pinax.models import Snapshot

    ingest("2026-01-01", FILES)
    with pytest.raises(BuildError, match="could not read"):
        ingest("2026-02-01", [], ("",))
    with session_scope() as s:
        assert [(x.status, "could not read" in x.message) for x in s.scalars(select(Snapshot).order_by(Snapshot.id))] == [
            ("ready", False), ("failed", True)]
    assert _line("2026-02")["charge"] == "80.00"  # the last scan that worked


def test_the_statement_and_the_forecast_say_so(client, ingest):
    ingest("2026-01-01", FILES)
    ingest("2026-02-01", _without("alpha_lab", "orphans"), ("alpha_lab", "orphans"))
    login(client, "ivy")
    out = client.get("/api/admin/costs/charges", params={"month": "2026-02"}).json()
    assert out["unbilled"][0]["size"] == out["unbilled"][0]["unread"] == 2 * TB
    assert out["by_filesystem"][0]["unread"] == 80 * TB
    rows = csv.DictReader(io.StringIO(client.get("/api/admin/costs/charges", params={"month": "2026-02", "fmt": "csv"}).text))
    assert {r["lab"]: int(r["unread_bytes"]) for r in rows} == {"alpha": 80 * TB, "beta": 0, "": 2 * TB}
    from pinax.charges import charges_ahead
    from pinax.db import session_scope

    with session_scope() as s:
        ahead = {e["lab"]["slug"]: e for e in charges_ahead(s, now=datetime(2026, 2, 10)).values()}
    assert ahead["alpha"]["months"][0]["charge"] == "80.00"


# ---------- Cleanup plans ----------

def _plan(client) -> dict:
    login(client, "ada")
    (lab,) = client.get("/api/plans").json()["labs"]
    return lab


def _add(client, path: str, action: str = "delete") -> None:
    login(client, "ada")
    r = client.post("/api/plans", json={"fs": "fast", "path": f"{ROOT}/{path}", "action": action})
    assert r.status_code == 200, r.text


def test_an_unreadable_folder_does_not_finish_a_plan(client, ingest):
    """Planned to be deleted, then its lab's folder cannot be read: not done, and nothing freed or saved."""
    ingest("2026-01-01", FILES)
    _add(client, "alpha_lab/runs/2024")
    before = _plan(client)
    assert not before["items"][0]["unread"]
    ingest("2026-02-01", _without("alpha_lab"), ("alpha_lab",))
    after = _plan(client)
    (item,) = after["items"]
    assert item["progress"] == {"status": "to do", "freed": 0, "since": None} and item["mark"]["status"] == "here"
    assert item["unread"] == "all" and item["now"]["bytes"] == 40 * TB
    assert item["now"]["taken_at"] == "2026-01-01T00:00:00Z"
    assert after["savings"] == before["savings"] and after["savings"]["monthly"] == "40.00"
    ingest("2026-03-01", _without("alpha_lab/runs/2024"))  # readable again: it has gone
    (item,) = _plan(client)["items"]
    assert item["progress"] == {"status": "done", "freed": 40 * TB, "since": "2026-03-01T00:00:00Z"} and not item["unread"]


def test_a_planned_folder_with_an_unreadable_one_inside(client, ingest):
    """What was deleted beside the unreadable folder counts; the unreadable folder's data does not."""
    ingest("2026-01-01", FILES)
    _add(client, "alpha_lab/runs")
    ingest("2026-02-01", _without("alpha_lab/runs/2024"), ("alpha_lab/runs/2024",))
    (item,) = _plan(client)["items"]
    assert item["progress"]["status"] == "to do" and item["now"]["bytes"] == 70 * TB and item["unread"] == "part"
    ingest("2026-03-01", _without("alpha_lab/runs"), ("alpha_lab/runs/2024",))
    (item,) = _plan(client)["items"]
    assert (item["progress"]["status"], item["progress"]["freed"]) == ("partly done", 30 * TB)


def test_compressing_a_folder_that_cannot_be_read(client, ingest):
    ingest("2026-01-01", FILES)
    _add(client, "alpha_lab/runs/2024", "compress")
    before = _plan(client)["savings"]
    assert before["freed"] == 20 * TB  # half of a BAM
    ingest("2026-02-01", _without("alpha_lab"), ("alpha_lab",))
    assert _plan(client)["savings"] == before


# ---------- Charges by tag, and collections ----------

def test_charges_split_by_tag_keep_an_unreadable_folders_share(client, ingest):
    ingest("2026-01-01", FILES)
    login(client, "ivy")
    from pinax import marks
    from pinax.db import session_scope
    from pinax.models import Filesystem, FolderTag, Tag
    from pinax.snapshots import cold_bucket

    with session_scope() as s:
        mark = marks.mark_folder(s, s.scalar(select(Filesystem)), f"{ROOT}/alpha_lab/runs", cold_from=cold_bucket())
        s.add(FolderTag(mark_id=mark.id, tag_id=s.scalar(select(Tag.id).where(Tag.key == "grant")), value="R01"))
    ingest("2026-02-01", _without("alpha_lab"), ("alpha_lab",))
    ingest("2026-03-01", _without("alpha_lab/runs/2024"), ("alpha_lab/runs/2024",))
    for month in ("2026-02", "2026-03"):
        split = client.get("/api/charges/split", params={"lab": "alpha", "month": month}).json()["split"]
        assert [(v["value"], v["charge"]) for v in split["values"]] == [("R01", "70.00")], month
        assert Decimal(split["untagged"]) == 10, month


def test_rebuilding_takes_back_what_an_earlier_version_said(client, ingest):
    """A plan an earlier Pinax called done, from a scan that could not read the folder: rebuilding that scan's index
    looks at it again. One that was really gone before stays so."""
    from pinax.db import session_scope
    from pinax.models import FolderStat, MarkedFolder, MarkedFolderStat, Snapshot, UnreadFolder
    from pinax.snapshots import rebuild_snapshot

    ingest("2026-01-01", FILES)
    _add(client, "alpha_lab/runs/2024")
    _add(client, "alpha_lab/notes")
    ingest("2026-02-01", _without("alpha_lab/notes"))
    last = ingest("2026-03-01", _without("alpha_lab"), ("alpha_lab",))
    with session_scope() as s:  # as 0.14.0 left it
        s.query(UnreadFolder).delete()
        s.query(FolderStat).update({"unread_bytes": 0})
        for mark in s.scalars(select(MarkedFolder)):
            mark.status = "gone"
            s.query(MarkedFolderStat).filter_by(mark_id=mark.id, snapshot_id=last).delete()
            s.add(MarkedFolderStat(mark_id=mark.id, snapshot_id=last, taken_at=datetime(2026, 3, 1), present=False))
    assert {i["progress"]["status"] for i in _plan(client)["items"]} == {"done"} and _line("2026-03")["charge"] == "0.00"
    with session_scope() as s:
        rebuild_snapshot(s, s.get(Snapshot, last), progress=lambda m: None)
    items = {i["name"]: i for i in _plan(client)["items"]}
    assert (items["2024"]["progress"]["status"], items["2024"]["unread"]) == ("to do", "all")
    assert items["notes"]["progress"] == {"status": "done", "freed": 10 * TB, "since": "2026-02-01T00:00:00Z"}
    assert _line("2026-03")["charge"] == "70.00"
