import io
import zipfile

import pytest

from fileloom.cli import process
from fileloom.core import PACK, convert


@pytest.mark.parametrize("fmt", PACK)
def test_truncated_archive_creates_no_output(tmp_path, fmt):
    path = tmp_path / ("note.txt." + fmt)
    data = convert("note.txt", b"hello" * 128, fmt)
    path.write_bytes(data[:-6])
    with pytest.raises(ValueError):
        process(path, "unpack")
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("fmt", PACK)
def test_wrong_header(fmt):
    data = convert("note.txt", b"hello" * 128, fmt)
    with pytest.raises(ValueError):
        convert("note.txt." + fmt, b"BAD!" + data[4:], "unpack")


def test_multi_member_zip():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("a", "one")
        z.writestr("b", "two")
    with pytest.raises(ValueError, match="single-file"):
        convert("notes.zip", stream.getvalue(), "unpack")


def test_zip_member_never_selects_destination(tmp_path):
    path = tmp_path / "note.txt.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("other.txt", b"hello")
    process(path, "unpack")
    assert (tmp_path / "note.txt").read_bytes() == b"hello"
    assert not (tmp_path / "other.txt").exists()
