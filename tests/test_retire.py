# SPDX-License-Identifier: Apache-2.0
"""Retiring a filesystem and bringing it back: labs are charged for it until the start of the day it was retired,
against brute force hour by hour; months before keep their charges; and it leaves the reports, not the catalog."""

import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction

import pytest
from conftest import FILES, ROOT, login
from scanfix import write_scan
from sqlalchemy import select
from test_charges import OCT, SEPT, _brute, _close, _lines, _mine, billing, members  # noqa: F401 - fixtures too
from test_charges_split import _brute as split_brute
from test_charges_split import split  # noqa: F401
from test_plans import ALPHA, _add, planner, priced  # noqa: F401

from pinax import filesystems
from pinax.costs import CostError
from pinax.db import session_scope
from pinax.models import AuditEvent, Filesystem, Retirement, Snapshot

NOW = datetime(2026, 12, 20, 9)


def _change(what: str, day: str | None = None, *, slug: str = "fast", now: datetime = NOW) -> date:
    with session_scope() as s:
        fs = s.scalar(select(Filesystem).where(Filesystem.slug == slug))
        return getattr(filesystems, what)(s, None, fs, day, now=now)


def _total(month: str, slug: str = "fast") -> str:
    from pinax.charges import monthly_charges

    with session_scope() as s:
        out = monthly_charges(s, month, now=NOW)
        return next((f["charge"] for f in out["by_filesystem"] if f["fs"] == slug), "none")


# ---------- What is charged ----------

@pytest.mark.parametrize(("month", "retired", "back"), [
    (SEPT, "2026-09-15", None), (SEPT, "2026-09-22", None), (SEPT, "2026-09-08", "2026-09-19"),
    (OCT, "2026-10-02", None), (OCT, "2026-09-10", "2026-10-20")],
    ids=["mid-month", "after the last change", "a gap", "early in the month", "back in a later month"])
def test_charged_only_while_in_use(billing, month, retired, back):  # noqa: F811
    _change("retire", retired)
    if back:
        _change("restore", back)
    off = datetime.fromisoformat(retired), datetime.fromisoformat(back) if back else datetime.max
    want = _brute(month, used=lambda at: not off[0] <= at < off[1])
    lines, nobody, _ = _lines(month)
    for lab in ("alpha", "beta", "core"):
        got = lines.get(lab)
        assert (got.size, got.billable, got.charge) == tuple(want[lab][k] for k in ("size", "billable", "charge")), lab
    assert nobody.size == want[None]["size"]
    assert want["core"]["charge"] > 0


def test_months_before_keep_their_charges_and_months_after_have_none(billing):  # noqa: F811
    before = _total("2026-09"), _total("2026-10")
    _change("retire", "2026-11-01")
    assert (_total("2026-09"), _total("2026-10")) == before and Decimal(before[0]) > 0
    assert _total("2026-11") == "none" and _total("2026-12") == "none"


def test_bringing_it_back(billing):  # noqa: F811
    before = [_total(f"2026-{m}") for m in ("09", "10", "11", "12")]
    _change("retire", "2026-10-15")
    assert _change("restore") == NOW.date()  # from today: what it was out of use for is not charged
    after = [_total(f"2026-{m}") for m in ("09", "10", "11", "12")]
    assert after[0] == before[0] and Decimal(0) < Decimal(after[1]) < Decimal(before[1])
    assert after[2] == "none" and Decimal(0) < Decimal(after[3]) < Decimal(before[3])
    # Retired by mistake: from the day it was retired, it is as if it never was.
    _change("retire", "2026-12-20")
    _change("restore", "2026-12-20")
    assert [_total(f"2026-{m}") for m in ("09", "10", "11", "12")] == after


def test_days_that_make_no_sense_are_refused(billing):  # noqa: F811
    def refused(what: str, day: str | None, why: str) -> None:
        with pytest.raises((filesystems.FilesystemError, CostError), match=why):
            _change(what, day)

    refused("restore", None, "is not retired")
    refused("retire", "2026-12-21", "has not come yet")
    refused("retire", "15 December", "YYYY-MM-DD")
    _change("retire", "2026-10-15")
    refused("retire", "2026-10-20", "already retired on 2026-10-15")
    refused("restore", "2026-10-14", "was in use until 2026-10-15")
    refused("restore", "2026-12-21", "has not come yet")
    _change("restore", "2026-11-03")
    refused("retire", "2026-11-02", "out of use from 2026-10-15 until 2026-11-03")
    assert _change("retire", "2026-11-03") == date(2026, 11, 3)


def test_closed_months_stay_as_they_were(members):  # noqa: F811
    login(members, "ivy")
    assert _close(members, "2026-09").status_code == 200
    final = _total("2026-09")
    with pytest.raises(CostError, match="September 2026 is closed"):
        _change("retire", "2026-09-15")
    _change("retire", "2026-10-01")
    assert _total("2026-09") == final
    with session_scope() as s:  # closed while it was out of use: bringing it back from then would charge for it
        from pinax.charges import close_month

        close_month(s, None, "2026-10", now=NOW)
    with pytest.raises(filesystems.FilesystemError, match="October 2026 is closed"):
        _change("restore", "2026-10-20")
    _change("restore", "2026-11-01")
    assert _total("2026-09") == final and _total("2026-10") == "none" and Decimal(_total("2026-11")) > 0


def test_a_lab_sees_its_past_charge_and_none_ahead(members, monkeypatch):  # noqa: F811
    _change("retire", "2026-10-05", now=datetime(2026, 10, 10, 12))
    out = _mine(members, "ada", month="2026-10").json()["labs"][0]
    fast = next(f for f in out["filesystems"] if f["fs"] == "fast")
    assert fast["retired"] == "2026-10-05" and [p["to"] for p in fast["periods"]] == ["2026-10-05T00:00:00Z"]
    assert all(f["open"] for f in fast["folders"])  # its folders can still be opened
    assert "fast" not in {f["fs"] for f in (out["ahead"] or {"filesystems": []})["filesystems"]}
    assert Decimal(out["history"][1]["total"]) > Decimal(out["total"]) > 0


def test_split_by_tag_while_in_use(split):  # noqa: F811
    """A tag's share is of the storage charged for, so the parts still add up to the lab's charge."""
    from pinax.charges import split_by_tag
    from pinax.models import Lab, Tag

    _change("retire", "2026-09-16")
    want = split_brute(used=lambda at: at < datetime(2026, 9, 16))
    with session_scope() as s:
        out = split_by_tag(s, s.scalar(select(Lab).where(Lab.slug == "alpha")), "2026-09",
                           s.scalar(select(Tag.id).where(Tag.key == "grant")), now=NOW)
    assert Decimal(out["total"]) > 0
    for v in out["values"]:
        assert abs(Fraction(Decimal(v["charge"])) - want[v["value"]] / 720 * 10) <= Fraction(1, 50), v  # 10 per TB a month
    parts = sum(Decimal(v["charge"]) for v in out["values"]) + Decimal(out["untagged"])
    assert abs(parts - Decimal(out["total"])) <= Decimal("0.02")


# ---------- Where it is shown ----------

def test_it_leaves_the_reports_and_opens_by_its_address(client):
    login(client, "ada")
    assert client.get("/api/home").json()["folders"]
    place = {"fs": "fast", "path": f"{ROOT}/alpha_lab"}
    _change("retire")
    config = client.get("/api/config").json()
    assert config["filesystems"] == [] and config["retired_filesystems"][0]["retired"] == "2026-12-20"
    assert client.get("/api/home").json()["folders"] == []
    assert client.get("/api/tree", params=place).status_code == 200  # as before
    assert client.get("/api/history", params=place).status_code == 200
    login(client, "nobody")
    assert client.get("/api/tree", params=place).status_code == 404  # and no one gains access
    login(client, "ivy")
    assert client.get("/api/admin/overview").json()["filesystems"] == []
    assert client.get("/api/admin/capacity").json()["filesystems"] == []
    events = client.get("/api/admin/audit", params={"fs": "fast", "action": "filesystem"}).json()["events"]
    assert [e["action"] for e in events] == ["filesystem.retired"]


def test_no_metrics_so_no_alerts(client):
    """Every alert about a filesystem is on its own metrics, so one that is no longer scanned raises none."""
    from pinax.metrics import _catalog_families

    def about_fast() -> set[str]:
        with session_scope() as s:
            return {x.name for f in _catalog_families(s) for x in f.samples if x.labels.get("filesystem") == "fast"}

    assert "pinax_scan_last_success_timestamp_seconds" in about_fast()
    _change("retire")
    assert about_fast() == set()
    _change("restore")
    assert "pinax_scan_last_success_timestamp_seconds" in about_fast()


def test_cleanup_plans(priced):  # noqa: F811
    """What was planned on it is neither to do nor a saving to come, and nothing more is planned there."""
    first = _add(priced, "ada", f"{ALPHA}/projects/2015_old").json()
    assert first["progress"]["status"] == "to do"
    plan = lambda: priced.get("/api/plans").json()["labs"][0]
    assert Decimal(plan()["savings"]["monthly"]) > 0
    _change("retire")
    after = plan()
    item = after["items"][0]
    assert item["progress"] == {"status": "retired", "freed": 0, "since": None} and item["saving"]["saves"] is None
    assert Decimal(after["savings"]["monthly"]) == 0 and after["savings"]["filesystems"] == [] and after["savings"]["freed"] == 0
    r = _add(priced, "ada", f"{ALPHA}/projects/2025_new")
    assert r.status_code == 409 and "Fast is retired" in r.json()["detail"]
    assert priced.get("/api/plans/here", params={"fs": "fast", "path": f"{ALPHA}/projects"}).json()["plannable"] is False
    login(priced, "ivy")
    assert priced.get("/api/plans/all").json()["largest"] == []
    _change("restore")
    login(priced, "ada")
    assert plan()["items"][0]["progress"]["status"] == "to do" and Decimal(plan()["savings"]["monthly"]) > 0


def test_a_move_to_a_retired_filesystem_costs_nothing_there(priced):  # noqa: F811
    _add(priced, "ada", f"{ALPHA}/projects", "move", to="slow")
    before = priced.get("/api/plans").json()["labs"][0]["savings"]
    _change("retire", slug="slow")
    after = priced.get("/api/plans").json()["labs"][0]["savings"]
    assert [f["fs"] for f in before["filesystems"]] == ["fast", "slow"] and [f["fs"] for f in after["filesystems"]] == ["fast"]
    assert _add(priced, "ada", f"{ALPHA}/scratch", "move", to="slow").status_code in (404, 422)


def test_collections_leave_it_out(split):  # noqa: F811
    from pinax.models import Tag

    login(split, "ada")
    with session_scope() as s:
        grant = s.scalar(select(Tag.id).where(Tag.key == "grant"))
    ask = lambda: split.get("/api/tags/collection", params={"want": f"{grant}:A"}).json()
    assert ask()["folders"]
    _change("retire")
    assert ask()["folders"] == []


# ---------- Scans ----------

def _scan_of(folder, day: int):
    write_scan(folder, ROOT, FILES, started=datetime(2026, 10, day, 3, tzinfo=UTC))
    return folder


@pytest.fixture
def fast(env):
    with session_scope() as s:
        s.add(Filesystem(slug="fast", name="Fast", root=ROOT))
    return env


def test_scans_of_when_it_was_out_of_use_are_not_loaded(fast, tmp_path):
    from pinax.snapshots import IngestError, ingest_scan
    from pinax.watch import watch_pass

    _change("retire", "2026-10-05")
    folder = tmp_path / "scans"
    _scan_of(folder / "before", 4)
    late = _scan_of(folder / "after", 6)
    res = watch_pass(folder, verify=False, progress=lambda m: None)
    assert [p.rsplit("/", 1)[1] for p in res.ingested] == ["before"] and [p.rsplit("/", 1)[1] for p in res.skipped] == ["after"]
    with session_scope() as s:
        row = s.scalar(select(Snapshot).where(Snapshot.status == "skipped"))
        assert "retired on 2026-10-05" in row.message and "pinax filesystem restore fast" in row.message
    with session_scope() as s, pytest.raises(IngestError, match="retired on 2026-10-05"):
        ingest_scan(s, late, progress=lambda m: None)
    _change("restore", "2026-10-06")
    with session_scope() as s:
        assert ingest_scan(s, late, progress=lambda m: None).status == "ready"


def _pinax(monkeypatch, *args: str) -> int:
    from pinax.cli import main

    monkeypatch.setattr(sys, "argv", ["pinax", *args])
    try:
        main()
    except SystemExit as e:
        return int(e.code or 0)
    return 0


def test_the_commands(fast, monkeypatch, capsys):
    assert _pinax(monkeypatch, "filesystem", "retire", "nowhere") == 2 and "no filesystem nowhere" in capsys.readouterr().err
    assert _pinax(monkeypatch, "filesystem", "retire", "fast", "--on", "2026-10-05") == 0
    assert "not charged from 2026-10-05" in capsys.readouterr().out
    assert _pinax(monkeypatch, "filesystem", "list") == 0 and "retired 2026-10-05" in capsys.readouterr().out
    assert _pinax(monkeypatch, "filesystem", "retire", "fast") == 1 and "already retired" in capsys.readouterr().err
    assert _pinax(monkeypatch, "scan", "fast") == 2 and "is retired, so it is not scanned" in capsys.readouterr().err
    assert _pinax(monkeypatch, "filesystem", "restore", "fast", "--from", "2026-10-05") == 0
    assert "charged from 2026-10-05" in capsys.readouterr().out
    with session_scope() as s:
        assert s.scalar(select(Filesystem.active)) is True and s.scalar(select(Retirement.id)) is None
        events = s.scalars(select(AuditEvent).where(AuditEvent.action.like("filesystem.%")).order_by(AuditEvent.id)).all()
        assert [(e.action, e.detail["day"], e.detail["source"]) for e in events] == [
            ("filesystem.retired", "2026-10-05", "cli"), ("filesystem.restored", "2026-10-05", "cli")]


def test_a_new_filesystem_at_the_same_root_takes_the_scans(fast, tmp_path):
    from pinax.snapshots import ingest_scan

    _change("retire", "2026-10-05")
    with session_scope() as s:
        s.add(Filesystem(slug="fast2", name="Fast 2", root=ROOT))
    with session_scope() as s:
        assert ingest_scan(s, _scan_of(tmp_path / "s", 9), progress=lambda m: None).filesystem.slug == "fast2"
