"""L'exportació per a Commons exclou dades locals i identifica la revisió."""

import json
from pathlib import Path
import shutil
import subprocess
import tarfile

import pytest


@pytest.fixture
def repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    script = root / "scripts" / "export-runtime.py"
    script.parent.mkdir()
    shutil.copyfile(Path(__file__).parents[1] / "scripts" / script.name, script)
    for name in ["server.py", "recursos.py", "requirements.txt", "Dockerfile", ".dockerignore", "NOTICES.md", "LICENSE"]:
        (root / name).write_text("fixture\n")
    for name in ["playcore", "src", "public", "h5p-libraries"]:
        (root / name).mkdir()
        (root / name / "fixture.txt").write_text("runtime\n")
    (root / ".gitignore").write_text(".env\ndata/\n")
    subprocess.run(["git", "init", "-q", root], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture"], cwd=root, check=True)
    (root / ".env").write_text("SYNTHETIC_TEST_VALUE=excluded\n")
    (root / "data").mkdir()
    (root / "data" / "activity.json").write_text('{"local": true}')
    return root, script


def test_runtime_archive_contains_only_committed_service_and_revision(repository, tmp_path):
    root, script = repository
    output = tmp_path / "runtime.tar"
    subprocess.run(["python3", script, "--output", output], check=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    with tarfile.open(output) as archive:
        names = set(archive.getnames())
        assert {"server.py", "src/fixture.txt", "public/fixture.txt", ".dockerignore", "UPSTREAM.json"} <= names
        assert not names.intersection({".env", ".gitignore", "scripts/export-runtime.py", "data/activity.json"})
        assert json.load(archive.extractfile("UPSTREAM.json"))["revision"] == revision


def test_runtime_export_rejects_uncommitted_source(repository, tmp_path):
    root, script = repository
    (root / "server.py").write_text("uncommitted change\n")
    output = tmp_path / "runtime.tar"
    result = subprocess.run(["python3", script, "--output", output], capture_output=True)
    assert result.returncode != 0
    assert not output.exists()
