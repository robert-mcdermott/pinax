# SPDX-License-Identifier: Apache-2.0
"""What the review before the pilot left for later: files whose dates no calendar has, searches kept past their time or
their asker's access, downloads made at the same moment, cells a spreadsheet would run, old sign-ins, and what a page
of Pinax may load."""

import csv
import io
import re
import threading
from datetime import timedelta

import pytest
from conftest import FILES, ROOT, USERS, login
from test_jobs import _rows, _wait

from pinax import jobs
from pinax.db import session_scope, utcnow
from pinax.models import Filesystem, LabFolder, LabMembership, LoginSession, SearchJob, User


def _search(client, who: str, **asked) -> dict:
    login(client, who)
    return _wait(client, client.post("/api/files/jobs", params={"q": "*", **asked}).json()["id"])


def _site(tmp_path, files: list[dict], users: dict) -> None:
    from scanfix import write_scan

    from pinax.snapshots import ingest_scan

    with session_scope() as s:
        s.add_all([Filesystem(slug="fast", name="Fast", root=ROOT),
                   User(username="ivy", display_name="Ivy", email="ivy@example.org", is_admin=True)])
    write_scan(tmp_path / "s", ROOT, files, users=users)
    with session_scope() as s:
        ingest_scan(s, tmp_path / "s", fs_slug="fast", progress=lambda m: None)


@pytest.fixture
def web():
    from fastapi.testclient import TestClient

    from pinax.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield login(c, "ivy")


# ---------- Dates no calendar has ----------

@pytest.mark.parametrize(("days", "shown"), [(-3_000_000, "9999-12-31T23:59:59Z"), (800_000, "0001-01-01T00:00:00Z")])
def test_a_file_dated_outside_the_calendar_does_not_stop_a_scan(env, tmp_path, web, days, shown):
    """Some filesystems keep any date a program sets. One file dated in the year 10240, or before the year 1, is shown
    at the nearest date there is, and the rest of the scan is not lost for it."""
    odd = {"path": "alpha_lab/odd.bam", "size": 9, "age_days": days, "atime_days": days, "uid": 2001}
    _site(tmp_path, [*FILES, odd], USERS)
    place = {"fs": "fast", "path": f"{ROOT}/alpha_lab"}
    for page in ("home", "tree", "depth", "types", "owners", "files", "history", "changes", "changed"):
        assert web.get(f"/api/{page}", params=place).status_code == 200, page
    found = {f["name"]: f for f in web.get("/api/files", params=place).json()["files"]}
    assert (found["odd.bam"]["mtime"], found["odd.bam"]["atime"]) == (shown, shown)
    assert found["README"]["mtime"] == "2026-06-23T00:00:00Z"  # the others as they are
    job = _search(web, "ivy")
    assert _rows(web.get(f"/api/files/jobs/{job['id']}/csv").text) == _rows(web.get("/api/files", params={"fmt": "csv"}).text)


def test_a_scan_that_cannot_be_recorded_says_so(env, tmp_path, monkeypatch):
    """Whatever goes wrong after its index is built, it does not say *building* for ever, and can be loaded again."""
    from pinax import snapshots
    from pinax.models import Snapshot

    def broken(*_):
        raise ValueError("year 10240 is out of range")

    with monkeypatch.context() as m:
        m.setattr(snapshots, "_record_folder_stats", broken)
        with pytest.raises(ValueError, match="10240"):
            _site(tmp_path, FILES, USERS)
    with session_scope() as s:
        snap = s.query(Snapshot).one()
        assert (snap.status, snap.message, snap.index_dir or "") == ("failed", "year 10240 is out of range", "")
        assert not list(env.snapshot_root.rglob("index.duckdb"))
    with session_scope() as s:
        assert snapshots.ingest_scan(s, tmp_path / "s", progress=lambda m: None).status == "ready"


@pytest.mark.parametrize("day", ["9999-12-31", "0001-01-01"])
def test_the_last_and_first_days_there_are(client, day):
    login(client, "ivy")
    for page in ("tree", "files", "types", "history"):
        code = client.get(f"/api/{page}", params={"fs": "fast", "at": day}).status_code
        assert code == (200 if day > "2026" else 404), page  # the latest scan, or none by then


# ---------- Searches in the background ----------

def test_results_go_with_access_to_the_folders(client):
    job = _search(client, "ada")
    where = f"/api/files/jobs/{job['id']}"
    assert len(job["rows"]) == 7
    with session_scope() as s:
        s.query(LabMembership).filter_by(user_id=s.query(User).filter_by(username="ada").one().id).delete()
    assert [client.get(u).status_code for u in (where, f"{where}/csv")] == [404, 404]
    assert client.get("/api/files/jobs").json()["searches"] == [] and client.delete(where).status_code == 404
    login(client, "ivy")  # an administrator still sees it
    assert client.get(where).status_code == 200


def test_results_go_when_one_of_the_folders_does(client):
    """A search of two folders, one of which is another lab's now: its files are in the results."""
    with session_scope() as s:
        lab = s.query(LabFolder).filter_by(path="alpha_lab").one()
        s.add(LabFolder(lab_id=lab.lab_id, filesystem_id=lab.filesystem_id, path="alpha_lab2"))
    job, inside = _search(client, "ada"), _search(client, "ada", fs="fast", path=f"{ROOT}/alpha_lab/projects")
    assert job["files"] == 8
    with session_scope() as s:
        s.query(LabFolder).filter_by(path="alpha_lab2").delete()
    assert client.get(f"/api/files/jobs/{job['id']}").status_code == 404
    assert [j["id"] for j in client.get("/api/files/jobs").json()["searches"]] == [inside["id"]]


def test_a_former_administrators_whole_filesystem_results(client):
    job = _search(client, "ivy", fs="fast")
    assert job["files"] == len(FILES)
    with session_scope() as s:
        s.query(User).filter_by(username="ivy").one().is_admin = False
    assert client.get(f"/api/files/jobs/{job['id']}").status_code == 404


def _age(job_id: int, **by) -> None:
    with session_scope() as s:
        s.get(SearchJob, job_id).created_at = utcnow() - timedelta(**by)


def test_results_end_on_the_day_they_say(client):
    """Without waiting for Pinax to restart; and what has ended is deleted while it runs."""
    from pinax.main import tidy

    old, new, busy = _search(client, "ivy"), _search(client, "ivy"), _search(client, "ivy")
    _age(old["id"], days=7, minutes=1)
    _age(new["id"], days=6, hours=23)
    _age(busy["id"], days=8)
    with session_scope() as s:
        s.get(SearchJob, busy["id"]).status = "running"  # not under its own searcher
    assert client.get(f"/api/files/jobs/{old['id']}/csv").status_code == 404
    assert [j["id"] for j in client.get("/api/files/jobs").json()["searches"]] == [new["id"]]
    tidy()
    assert [jobs.job_dir(j["id"]).exists() for j in (old, new, busy)] == [False, True, True]
    with session_scope() as s:
        assert {j.id for j in s.query(SearchJob)} == {new["id"], busy["id"]}


def test_downloads_asked_for_together_are_each_whole(client, monkeypatch):
    """The second is not given the file the first is still writing."""
    import duckdb

    from pinax.api.explore import COLUMNS

    job = _search(client, "ivy")
    halfway, go_on, got = threading.Event(), threading.Event(), {}
    real = duckdb.connect

    class Slow:  # writes half of its CSV, then waits
        def __init__(self):
            self.con = real()

        def __enter__(self):
            return self

        def __exit__(self, *_):
            self.con.close()

        def execute(self, sql, *args):
            if sql.startswith("COPY") and threading.current_thread().name == "first":
                self.con.execute(sql, *args)
                path = re.search(r"TO '([^']+)'", sql)[1]
                with open(path, "r+b") as f:
                    whole = f.read()
                    f.truncate(len(whole) // 2)
                halfway.set()
                go_on.wait(10)
                with open(path, "wb") as f:
                    f.write(whole)
                return None
            return self.con.execute(sql, *args)

    monkeypatch.setattr(jobs.duckdb, "connect", Slow)

    def ask(name: str) -> None:
        with session_scope() as s:
            got[name] = jobs.write_csv(s.get(SearchJob, job["id"]), COLUMNS).read_text()

    first = threading.Thread(target=ask, args=("first",), name="first")
    first.start()
    assert halfway.wait(10)
    ask("second")
    go_on.set()
    first.join()
    assert len(_rows(got["second"])) == len(FILES) and got["first"] == got["second"]
    assert sorted(p.name for p in jobs.job_dir(job["id"]).glob("*.csv*")) == ["found.csv"]  # nothing half made is left


# ---------- CSV in a spreadsheet ----------

def _would_run(text: str) -> set[str]:
    return {v for r in list(csv.reader(io.StringIO(text)))[1:] for v in r if re.match(r"[=+\-@\t\r]", v) and not re.fullmatch(r"[-+]?[\d.]+", v)}


def test_no_download_has_a_cell_a_spreadsheet_would_run(env, tmp_path, web):
    """Anyone who can name a file, or mistype a username, chooses what some cells hold."""
    _site(tmp_path, [{"path": "alpha_lab/run.=1+1", "size": 9, "age_days": 5, "uid": 2001},
                     {"path": "alpha_lab/run.@sum(a1)", "size": 8, "age_days": 5, "uid": 2002},
                     {"path": "alpha_lab/a.-5", "size": 7, "age_days": 5, "uid": 2002}], {2001: "=1+2", 2002: "abe"})
    with session_scope() as s:
        s.add(User(username="eve", display_name='=HYPERLINK("https://example.org","Eve")', email="", is_admin=True))
        s.query(Filesystem).one().name = "+Fast"
    login(web, "eve")
    assert web.post("/api/admin/access-review/sign-off", json={"note": "seen"}).status_code == 201
    login(web, "ivy")
    job = _search(web, "ivy")
    files = web.get("/api/files", params={"fmt": "csv"}).text
    assert [(r["ext"], r["owner"]) for r in _rows(files)] == [("'=1+1", "'=1+2"), ("'@sum(a1)", "abe"), ("-5", "abe")]
    assert _rows(web.get(f"/api/files/jobs/{job['id']}/csv").text) == _rows(files)
    assert web.get("/api/files").json()["files"][0]["ext"] == "=1+1"  # as it is, for a page or a script
    for url in ("files", "admin/audit", "admin/access-review", "admin/costs/charges"):
        got = web.get(f"/api/{url}", params={"fmt": "csv"})
        assert got.status_code == 200 and "," in got.text.splitlines()[0] and not _would_run(got.text), url
    assert "'=HYPERLINK" in web.get("/api/admin/audit", params={"fmt": "csv"}).text


# ---------- Old sign-ins ----------

def test_sign_ins_that_have_ended_are_not_kept(client):
    from pinax import signin
    from pinax.main import tidy

    with session_scope() as s:
        ada = s.query(User).filter_by(username="ada").one()
        for hours in (-24, -1, 12):
            signin.start_session(s, ada, "10.0.0.1", hours=hours)
    tidy()
    with session_scope() as s:
        assert [x.expires_at > utcnow() for x in s.query(LoginSession)] == [True]


def test_housekeeping_goes_on_after_a_failure(catalog, monkeypatch):
    from fastapi.testclient import TestClient

    from pinax import main

    ran, twice = [], threading.Event()

    def tidy():
        ran.append(1)
        if len(ran) >= 3:
            twice.set()
        if len(ran) == 2:
            raise RuntimeError("the catalog is away")

    monkeypatch.setattr(main, "tidy", tidy)
    monkeypatch.setattr(main, "TIDY_EVERY", 0.01)
    with TestClient(main.app):
        assert twice.wait(10)


# ---------- What a page may load ----------

def test_pages_run_only_pinaxs_own_scripts(client):
    from pinax.main import STATIC

    for url in ("/", "/app/", "/js/core.js", "/api/home"):
        rules = dict(r.strip().split(" ", 1) for r in client.get(url).headers["content-security-policy"].split(";"))
        assert rules["script-src"] == "'self'" and rules["default-src"] == "'self'" and rules["object-src"] == "'none'"
        assert rules["frame-ancestors"] == "'none'" and rules["base-uri"] == "'none'"
    assert "content-security-policy" not in client.get("/api/docs").headers  # its scripts come from elsewhere
    pages = [p.read_text() for p in STATIC.rglob("*.html")]
    from pinax.oidc import _page

    pages.append(_page("Signed out", "", []).body.decode())
    for page in pages:  # none has a script the policy would stop
        assert "<script" in page and not re.search(r"<script(?![^>]*\ssrc=\"/js/)|\son\w+=\"|javascript:", page)
        for src in re.findall(r"<script[^>]*src=\"/([^\"]+)", page):
            assert (STATIC / src).is_file(), src


# ---------- Days of scans ----------

def test_the_days_of_scans_say_when(client):
    """The page shows the day where the reader is, which can be the day before or after UTC's."""
    login(client, "ivy")
    with session_scope() as s:
        from pinax.models import Snapshot

        s.query(Snapshot).one().started_at = utcnow().replace(year=2026, month=10, day=2, hour=5, minute=30, second=0, microsecond=0)
    (day,) = client.get("/api/scan-days", params={"fs": "fast"}).json()["days"]
    assert (day["day"], day["taken_at"]) == ("2026-10-02", "2026-10-02T05:30:00Z")
