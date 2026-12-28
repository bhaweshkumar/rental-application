"""REQ-3004, REQ-3005: filename sanitization, path safety, 0700 folders."""
import os
import uuid

import pytest

from app.services.attachments import store


@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd", "passwd"), ("C:\\x.jpg", "x.jpg"), ("a\0b.jpg", "ab.jpg"), ("", "attachment"),
    (None, "attachment"), ("..", "attachment"), ("a\nb.jpg", "ab.jpg"), ("dir/sub/photo.png", "photo.png"),
])
def test_sanitize_name(raw, expected):
    assert store.sanitize_name(raw) == expected


def test_sanitize_name_limits_length():
    assert len(store.sanitize_name("x" * 5000 + ".jpg")) == 120


def test_uuid_only_paths():
    d = str(uuid.uuid4())
    assert store.is_uuid(d) and not store.is_uuid("../x") and not store.is_uuid(d.upper()) and not store.is_uuid(d + "/..")
    with pytest.raises(store.StorageUnsafe):
        store.deal_dir("../x", create=True)
    with pytest.raises(store.StorageUnsafe):
        store.file_path(d, "../../etc/passwd")
    p = store.file_path(d, str(uuid.uuid4()))
    assert store.root().resolve() in p.resolve().parents


def test_folders_are_0700_and_symlink_refused(tmp_path):
    os.umask(0o000)
    try:
        d = str(uuid.uuid4())
        folder = store.deal_dir(d, create=True)
    finally:
        os.umask(0o022)
    assert oct(os.stat(store.root()).st_mode & 0o777) == "0o700"
    assert oct(os.stat(folder).st_mode & 0o777) == "0o700"
    other = str(uuid.uuid4())
    (tmp_path / "elsewhere").mkdir()
    os.symlink(tmp_path / "elsewhere", store.root() / other)
    with pytest.raises(store.StorageUnsafe):
        store.deal_dir(other, create=True)
    with pytest.raises(store.StorageUnsafe):
        store.file_path(other, str(uuid.uuid4()))


def test_default_root_is_never_the_repo(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("ATTACHMENTS_DIR", "")
    get_settings.cache_clear()
    assert str(store.root()).endswith(".rental-platform/attachments")
