import pytest

from benchmarks import compression


def test_corruption_invalidates_measurement(monkeypatch):
    monkeypatch.setattr(compression, "convert", lambda *args: b"corrupt")
    with pytest.raises(RuntimeError, match="round trip"):
        compression.measure(b"source", "gz", 1)
