"""Source provenance excludes untracked data and detects changed bytes."""
import hashlib
import subprocess
import zipfile

from scripts.source_archive import build_source_archive


def test_tracked_source_archive(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    subprocess.run(["git", "init", "-q"], check=True)
    (repo / "source.txt").write_text("official source", encoding="utf-8")
    subprocess.run(["git", "add", "source.txt"], check=True)
    subprocess.run(["git", "-c", "user.email=test@example.invalid", "-c",
                    "user.name=Test", "commit", "--no-gpg-sign", "-qm", "fixture"], check=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    (repo / "source.txt").write_text("modified working copy", encoding="utf-8")
    (repo / "private-state.json").write_text("untracked fixture", encoding="utf-8")
    archive, checksum = build_source_archive(tmp_path / "output")
    assert revision in archive.name
    with zipfile.ZipFile(archive) as z:
        assert z.read("personal-ai-os/source.txt") == b"official source"
        assert "personal-ai-os/private-state.json" not in z.namelist()
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert checksum.read_text() == f"{digest}  {archive.name}\n"
    assert hashlib.sha256(archive.read_bytes() + b"changed").hexdigest() != digest
