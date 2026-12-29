"""Què ix de Play cap a altres persones, cap als registres i cap a la memòria."""

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from test_play_reviews import activity, play  # noqa: F401
from test_play_robustness import ROOT, free_port

sys.path.insert(0, str(ROOT))

from playcore import store  # noqa: E402

QUIZ = {"type": "true-false", "title": "Prova", "question": "Enunciat", "correct": True}
ITEM = "img-" + "a" * 64


@pytest.fixture
def server(tmp_path):
    processes = []

    def start(**env):
        port = free_port()
        log = (tmp_path / "play.log").open("w")
        process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, stdout=log, stderr=log,
            env={**os.environ, "HOST": "127.0.0.1", "PORT": str(port), "PLAY_DATA_DIR": str(tmp_path / "data"), **env},
        )
        processes.append(process)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health").read()
                return f"http://127.0.0.1:{port}"
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("Play no ha arrancat")

    yield start
    for process in processes:
        process.terminate()
        process.wait(timeout=5)


def post(base, path, payload):
    request = urllib.request.Request(base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read())


def test_public_activity_never_says_which_account_made_it(play):  # noqa: F811
    request, _, origin, _ = play
    pupil = activity(request)
    request("/api/submissions/" + pupil, {"revision": 0}, "student-a")
    assert request("/api/reviews/" + pupil, {"decision": "approve", "revision": 1}, "teacher")[0] == 200
    teacher = activity(request, "teacher")
    for key, owner in ((pupil, "student-a"), (teacher, "teacher")):
        for path in (f"/api/activities/{key}", "/api/activities", f"/api/activities/{key}/h5p/h5p.json",
                     f"/api/activities/{key}/h5p/content/content.json"):
            for user in ("", "student-b"):
                status, data = request(path, user=user)
                assert status == 200
                assert "owner_id" not in json.dumps(data) and owner not in json.dumps(data)


def test_media_from_other_services_is_not_a_page_of_this_site(server):
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = b'<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>'
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    try:
        base = server(PLAY_REBOST_API_URL=f"http://127.0.0.1:{upstream.server_port}")
        with urllib.request.urlopen(f"{base}/api/rebost/items/{ITEM}/content") as response:
            policies = response.headers.get_all("Content-Security-Policy")
        assert "sandbox" in policies
    finally:
        upstream.shutdown()
        upstream.server_close()


def test_log_keeps_the_route_but_not_the_query(server, tmp_path):
    base = server()
    urllib.request.urlopen(base + "/?launch_token=clau-inventada&q=text-privat").read()
    urllib.request.urlopen(base + "/api/activities?q=text-privat").read()
    log = (tmp_path / "play.log").read_text()
    assert "/api/activities" in log
    assert "clau-inventada" not in log and "text-privat" not in log


def test_previews_do_not_fill_the_memory(monkeypatch):
    monkeypatch.setattr(store, "PREVIEWS", {})
    monkeypatch.setattr(store, "PREVIEW_SIZES", {}, raising=False)
    monkeypatch.setattr(store, "MAX_PREVIEW_BYTES", 1000, raising=False)
    for index in range(20):
        store.remember_preview({"id": f"preview-{index:08d}", "text": "x" * 200})
    assert 1 <= len(store.PREVIEWS) <= 5
    assert "preview-00000019" in store.PREVIEWS
    store.remember_preview({"id": "preview-enormous", "text": "x" * 5000})
    assert list(store.PREVIEWS) == ["preview-enormous"]


def test_anonymous_storage_limit_is_optional(server):
    unlimited = server()
    for _ in range(3):
        post(unlimited, "/api/activities", QUIZ)
    limited = server(PLAY_ANONYMOUS_MAX_BYTES="1")
    with pytest.raises(urllib.error.HTTPError) as error:
        post(limited, "/api/activities", QUIZ)
    assert error.value.code == 507
    assert json.loads(error.value.read())["errors"]
    assert post(limited, "/api/previews", QUIZ)["id"].startswith("preview-")


def test_storage_limit_counts_the_saved_json(server, tmp_path):
    base = server(PLAY_ANONYMOUS_MAX_BYTES=str(len(json.dumps(QUIZ))))
    with pytest.raises(urllib.error.HTTPError) as error:
        post(base, "/api/activities", QUIZ)
    assert error.value.code == 507
    assert not list((tmp_path / "data").glob("activities/*/activity.json"))


def test_storage_limit_allows_exactly_one_concurrent_save(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setattr(store, "ACTIVITIES_DIR", tmp_path)
    items = [dict(QUIZ, title="Qüestió", id=f"{i:08d}") for i in range(4)]
    size = len(json.dumps(items[0], ensure_ascii=False, indent=2).encode())
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda item: store.save_activity(item, max_bytes=size), items))
    assert results.count(True) == 1
    assert [file.stat().st_size for file in tmp_path.glob("*/activity.json")] == [size]


def test_activity_without_account_is_opened_by_link_and_not_listed(server):
    base = server(EDUTICTAC_PLAY_ADMIN_TOKEN="admin-de-prova")

    def call(path, payload=None, **headers):
        body = json.dumps(payload).encode() if payload else None
        with urllib.request.urlopen(urllib.request.Request(base + path, data=body, headers={"Content-Type": "application/json", **headers})) as response:
            return json.loads(response.read())

    mine, other = {"X-Play-Creator": "clau-de-prova-0001"}, {"X-Play-Creator": "clau-de-prova-0002"}
    key = call("/api/activities", QUIZ, **mine)["id"]
    call("/api/activities", QUIZ)
    for headers in ({}, other, {"X-Admin-Token": "incorrecte"}):
        listed = call("/api/activities", **headers)
        assert (listed["items"], listed["total"]) == ([], 0)
    assert [item["id"] for item in call("/api/activities", **mine)["items"]] == [key]
    assert call("/api/activities", **{"X-Admin-Token": "admin-de-prova"})["total"] == 2
    assert call(f"/api/activities/{key}")["title"] == "Prova"
    assert call(f"/api/activities/{key}/h5p/h5p.json")["title"] == "Prova"
