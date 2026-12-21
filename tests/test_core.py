import io
import shutil
import wave

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from fileloom.cli import process
from fileloom.core import IMAGES, PACK, convert
from fileloom.web import app


@pytest.mark.parametrize("fmt", PACK)
def test_pack(fmt):
    data = bytes(range(256)) * 100
    output = convert("raw.dat", data, fmt)
    assert len(output) < len(data)
    assert convert("raw.dat." + fmt, output, "unpack") == data


@pytest.mark.parametrize("fmt", IMAGES + ["pdf"])
def test_image(fmt):
    f = io.BytesIO()
    Image.new("RGBA", (16, 12), "#ff000080").save(f, "PNG")
    data = convert("x.png", f.getvalue(), fmt)
    if fmt == "pdf":
        assert data.startswith(b"%PDF")
    else:
        assert Image.open(io.BytesIO(data)).size == (16, 12)


def test_documents():
    assert convert("x.docx", convert("a.txt", b"hello", "docx"), "txt") == b"hello"


@pytest.mark.parametrize("fmt", ["xlsx", "tsv", "json", "jsonl"])
def test_tables(fmt):
    data = b'name,id\r\n"=1+1",001\r\n'
    assert (
        convert("file." + fmt, convert("x.csv", data, fmt), "json")
        == b'[{"name":"=1+1","id":"001"}]'
    )


def test_overwrite(tmp_path):
    path = tmp_path / "a.png"
    path.write_bytes(b"x")
    process(path, "gz")
    with pytest.raises(FileExistsError):
        process(path, "gz")


def test_web():
    with TestClient(app, base_url="http://localhost") as client:
        url = "/convert?name=a.csv&target=json"
        assert client.post(url, content=b"a\n2").status_code == 415
        assert client.post(
            url, headers={"Content-Type": "application/octet-stream"}, content=b"a\n2"
        ).json() == [{"a": "2"}]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="optional")
def test_audio():
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(bytes(32000))
    assert convert("x.wav", f.getvalue(), "flac").startswith(b"fLaC")
