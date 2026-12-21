import pytest
from fastapi.testclient import TestClient
from fileloom.core import ConversionError, convert
from fileloom.web import app


@pytest.mark.parametrize(
    "name,target,code",
    [
        ("a.gz", "unpack", "invalid_archive"),
        ("a.png", "jpg", "invalid_image"),
        ("a.json", "csv", "invalid_table"),
        ("a.exe", "pdf", "unsupported_route"),
    ],
)
def test_private_input(name, target, code):
    with pytest.raises(ConversionError) as error:
        convert(name, b"sensitive", target)
    assert error.value.code == code
    assert "sensitive" not in str(error.value)


def test_http_category():
    with TestClient(app, base_url="http://localhost") as client:
        r = client.post(
            "/convert?name=x.png&target=jpg",
            content=b"bad",
            headers={"Content-Type": "application/octet-stream"},
        )
        assert r.status_code == 422
        assert r.headers["X-Fileloom-Error"] == "invalid_image"
