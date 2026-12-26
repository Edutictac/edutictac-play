"""El servidor sempre contesta encara que la petició o Commons fallen."""

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def silent_commons():
    """Accepta connexions i no contesta mai."""

    listener = socket.create_server(("127.0.0.1", 0))
    clients = []

    def accept():
        while True:
            try:
                clients.append(listener.accept()[0])
            except OSError:
                return

    threading.Thread(target=accept, daemon=True).start()
    yield listener.getsockname()[1]
    listener.close()
    for client in clients:
        client.close()


def start(tmp_path, **env):
    port = free_port()
    process = subprocess.Popen(
        [sys.executable, "server.py"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={**os.environ, "HOST": "127.0.0.1", "PORT": str(port), "PLAY_DATA_DIR": str(tmp_path), **env},
    )
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/health").read()
            return process, base
        except OSError:
            time.sleep(0.05)
    process.kill()
    raise RuntimeError("Play no ha arrancat")


@pytest.fixture
def play(tmp_path):
    process, base = start(tmp_path)
    yield base
    process.terminate()
    process.wait(timeout=3)


def post(url, body):
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_unexpected_json_and_huge_bodies_get_an_answer(play):
    assert post(play + "/api/activities", b"[]")[0] == 422
    status, data = post(play + "/api/activities", b" " * (9 * 1024 * 1024))
    assert status == 413 and data["errors"]


def test_expired_links_open_the_interface(play):
    with urllib.request.urlopen(play + "/0000dead") as response:
        assert "playApp" in response.read().decode()


def test_generated_json_is_revalidated(play):
    _, activity = post(play + "/api/activities", json.dumps({"type": "true-false", "title": "a", "question": "b", "correct": True}).encode())
    with urllib.request.urlopen(f"{play}/api/activities/{activity['id']}/h5p/content/content.json") as response:
        assert response.headers["Cache-Control"] == "no-cache"


def test_commons_that_never_answers_returns_bad_gateway(tmp_path, silent_commons):
    process, base = start(tmp_path, EDUTICTAC_ID_API_URL=f"http://127.0.0.1:{silent_commons}")
    try:
        body = {"activity_id": "abcdefgh", "assignment_id": "a", "result_id": "r", "score": 50}
        assert post(base + "/api/commons/score", json.dumps(body).encode())[0] == 502
    finally:
        process.terminate()
        process.wait(timeout=3)
