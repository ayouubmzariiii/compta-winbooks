"""New versions from GitHub: found, checked, and never anything else than the announced file."""
import hashlib

import httpx
import pytest

from compta import update
from compta.pipeline import Refused

DATA = b"MZ" + b"x" * 5000


def github(tag="v1.2.10", data=DATA, sha=None, url=None, code=200):
    def answer(r):
        if r.url.host == "api.github.com":
            return httpx.Response(code, json={"tag_name": tag, "assets": [{"name": update.FILE, "size": len(DATA), "digest": "sha256:" + (sha or hashlib.sha256(DATA).hexdigest()),
                                                                          "browser_download_url": url or f"https://github.com/{update.REPO}/releases/download/{tag}/{update.FILE}"}]})
        return httpx.Response(200, content=data)
    return httpx.MockTransport(answer)


@pytest.fixture(autouse=True)
def version(monkeypatch):
    monkeypatch.setattr(update, "VERSION", "1.2.9")
    monkeypatch.setattr(update, "state", {"version": "1.2.9", "latest": None, "checked": None, "busy": None, "error": None})
    update._found.clear()


def test_a_newer_version_is_found_and_downloaded(tmp_path):
    assert update.check(github())["latest"] == "1.2.10"  # 10 comes after 9
    assert update.download(tmp_path / "update", github()).read_bytes() == DATA
    for same in ("v1.2.9", "v1.2.8", "nightly"):
        assert update.check(github(same))["latest"] is None and not update._found


def test_another_file_is_never_kept(tmp_path):
    update.check(github())
    with pytest.raises(Refused, match="pas celui"):
        update.download(tmp_path, github(data=b"MZ something else"))
    assert not list(tmp_path.iterdir())
    for bad in (github(url="https://evil.example/" + update.FILE), github(sha="short"), github(code=404)):
        with pytest.raises(Refused):
            update.check(bad)


def test_only_the_installed_program_updates_itself(tmp_path):
    with pytest.raises(Refused, match="installé sur Windows"):
        update.install(tmp_path)
