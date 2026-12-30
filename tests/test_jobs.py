# SPDX-License-Identifier: Apache-2.0
"""Searches as background jobs (R13): run past a page's time limit, their results kept and downloaded, seen only by
whoever asked and administrators, stopped at their own time limit, and marked stopped if Pinax stopped."""

import csv
import io
import time

import pytest
from conftest import ROOT, login

from pinax import jobs


def _wait(client, job_id: int, seconds: float = 20) -> dict:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        job = client.get(f"/api/files/jobs/{job_id}").json()
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError("the search did not finish")


def test_a_search_of_a_whole_filesystem_in_the_background(client):
    login(client, "ivy")
    r = client.post("/api/files/jobs", params={"fs": "fast", "q": "*.ba?", "sort": "size"})
    assert r.status_code == 200, r.text
    job = _wait(client, r.json()["id"])
    assert job["status"] == "done" and job["files"] == 2 and job["bytes"] == 5050
    assert [f["name"] for f in job["rows"]] == ["run1.bam", "run1.bam.bai"]  # largest first, as asked
    found = client.get(f"/api/files/jobs/{job['id']}/csv")
    assert found.status_code == 200 and found.text.splitlines()[0].startswith("fs,path,") and len(_rows(found.text)) == 2
    listed = client.get("/api/files/jobs").json()
    assert [s["id"] for s in listed["searches"]] == [job["id"]] and listed["days"] == 7


@pytest.fixture
def two_filesystems(client, tmp_path):
    """The usual catalog and another filesystem, where account 2001 is someone else."""
    from scanfix import write_scan

    from pinax.db import session_scope
    from pinax.models import Filesystem, Lab, LabFolder
    from pinax.snapshots import ingest_scan

    with session_scope() as s:
        slow = Filesystem(slug="slow", name="Slow", root="/research/slow")
        s.add(slow)
        s.flush()
        s.add(LabFolder(lab_id=s.query(Lab).filter_by(slug="alpha").one().id, filesystem_id=slow.id, path="alpha_lab"))
    write_scan(tmp_path / "slow", "/research/slow", [
        {"path": "alpha_lab/old/run7.bam", "size": 4321, "age_days": 800.0001234, "uid": 4007},
        {"path": 'alpha_lab/old/a "quoted", name.bam', "size": 77, "age_days": 30, "uid": 2001},
        {"path": "alpha_lab/notes.txt", "size": 5, "age_days": 1, "uid": 4007}], users={4007: "sven", 4008: None, 2001: "ann"})
    with session_scope() as s:
        ingest_scan(s, tmp_path / "slow", progress=lambda m: None)
    return client


def _rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text, newline="")))


@pytest.mark.parametrize("sort", ["size", "oldest", "newest", "path"])
def test_a_search_of_every_filesystem_finds_what_the_page_does(two_filesystems, sort):
    """The same files in the same order, each on its own filesystem with its owner's name, and the same CSV."""
    client = two_filesystems
    login(client, "ivy")
    asked = {"q": "*.ba?", "sort": sort}
    page = client.get("/api/files", params=asked).json()["files"]
    assert {f["fs"] for f in page} == {"fast", "slow"} and "sven" in {f["owner"] for f in page}
    assert {(f["fs"], f["owner"]) for f in page if f["uid"] == 2001} == {("fast", "alice"), ("slow", "ann")}
    job = _wait(client, client.post("/api/files/jobs", params=asked).json()["id"])
    assert job["rows"] == page
    found = client.get(f"/api/files/jobs/{job['id']}/csv")
    assert _rows(found.text) == _rows(client.get("/api/files", params={**asked, "fmt": "csv"}).text)
    assert {r["fs"] for r in _rows(found.text)} == {"fast", "slow"}


def test_results_say_where_each_file_is_when_one_place_has_none(two_filesystems):
    """Whatever the first place searched, a file found only in the second is on the second's filesystem."""
    client = two_filesystems
    login(client, "ada")
    job = _wait(client, client.post("/api/files/jobs", params={"lab": "alpha", "q": "run7*"}).json()["id"])
    assert [(f["fs"], f["path"]) for f in job["rows"]] == [("slow", "/research/slow/alpha_lab/old/run7.bam")]


def test_results_kept_from_before_an_upgrade(two_filesystems):
    """Those written without owners' names, with a CSV made then: on the right filesystem, their owners by number."""
    import duckdb

    client = two_filesystems
    login(client, "ivy")
    job = _wait(client, client.post("/api/files/jobs", params={"q": "run*"}).json()["id"])
    folder = jobs.job_dir(job["id"])
    for part in folder.glob("part-*.parquet"):
        with duckdb.connect() as con:
            con.execute(f"CREATE TABLE t AS SELECT * EXCLUDE (owner) FROM read_parquet('{part}')")
            con.execute(f"COPY t TO '{part}' (FORMAT parquet)")
    (folder / "results.csv").write_text("path,name\n")
    after = client.get(f"/api/files/jobs/{job['id']}").json()["rows"]
    assert after == [f | {"owner": None} for f in job["rows"]] and {f["fs"] for f in after} == {"fast", "slow"}
    rows = _rows(client.get(f"/api/files/jobs/{job['id']}/csv").text)
    assert [(r["fs"], r["path"], r["owner"]) for r in rows] == [(f["fs"], f["path"], "") for f in after]


def test_who_may_search_and_see(client):
    login(client, "ada")
    assert client.post("/api/files/jobs", params={"fs": "fast", "q": "*.bam"}).status_code == 404  # the root: admins
    mine = client.post("/api/files/jobs", params={"fs": "fast", "path": f"{ROOT}/alpha_lab", "q": "*"}).json()
    assert _wait(client, mine["id"])["files"] == 7
    login(client, "ben")
    assert client.get(f"/api/files/jobs/{mine['id']}").status_code == 404
    assert client.get("/api/files/jobs").json()["searches"] == []
    login(client, "ivy")
    assert [s["by"] for s in client.get("/api/files/jobs").json()["searches"]] == ["Ada"]


def test_deleting_a_search_deletes_what_it_found(client):
    login(client, "ivy")
    job = _wait(client, client.post("/api/files/jobs", params={"fs": "fast"}).json()["id"])
    assert jobs.job_dir(job["id"]).exists()
    assert client.delete(f"/api/files/jobs/{job['id']}").status_code == 200
    assert not jobs.job_dir(job["id"]).exists()
    assert client.get(f"/api/files/jobs/{job['id']}").status_code == 404


def test_searches_left_running_are_stopped_when_pinax_starts(client):
    from pinax.db import session_scope
    from pinax.models import SearchJob, User

    with session_scope() as s:
        user = s.query(User).filter_by(username="ivy").one()
        s.add(SearchJob(user_id=user.id, request={"fs": "fast", "path": ROOT, "sort": "size", "filter": {}, "places": []},
                        status="running"))
    jobs.recover()
    login(client, "ivy")
    (job,) = client.get("/api/files/jobs").json()["searches"]
    assert job["status"] == "stopped" and "Pinax stopped" in job["message"]


def test_a_search_that_runs_too_long_is_stopped(client, monkeypatch):
    from pinax.config import get_settings
    from pinax.index import SnapshotIndex

    slow = "SELECT count(*) FROM range(100000000000) r WHERE md5(r.range::VARCHAR) LIKE '%pinax%'"
    monkeypatch.setattr(jobs, "get_settings", lambda: get_settings().model_copy(update={"job_timeout": 1}))
    monkeypatch.setattr(SnapshotIndex, "files_to", lambda self, *a, **k: self._raw(slow, []))
    login(client, "ivy")
    job = _wait(client, client.post("/api/files/jobs", params={"fs": "fast"}).json()["id"])
    assert job["status"] == "stopped" and "PINAX_JOB_TIMEOUT" in job["message"]
    assert client.get(f"/api/files/jobs/{job['id']}/csv").status_code == 409


@pytest.mark.parametrize("sort", ["nonsense"])
def test_an_unknown_sort_is_refused(client, sort):
    login(client, "ivy")
    assert client.post("/api/files/jobs", params={"fs": "fast", "sort": sort}).status_code == 422
