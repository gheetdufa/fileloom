"""Compare the complete worker path, including process startup."""

import gzip
import random
from statistics import median
from time import perf_counter

from fileloom.core import PACK, convert


def fixtures():
    logs = b"".join(f"{i},2026-01-01,upload,completed\n".encode() for i in range(32000))
    return {
        "logs": logs,
        "gzip logs": gzip.compress(logs, mtime=0),
        "random": random.Random(42).randbytes(1024**2),
    }


def measure(data, fmt, repeats=3):
    elapsed = []
    for _ in range(repeats):
        start = perf_counter()
        encoded = convert("fixture.bin", data, fmt)
        elapsed.append(1000 * (perf_counter() - start))
        if convert("fixture.bin." + fmt, encoded, "unpack") != data:
            raise RuntimeError(f"{fmt} round trip failed")
    return len(encoded), median(elapsed)


if __name__ == "__main__":
    print("| Fixture | Format | Input B | Output B | Saved | Encode ms |")
    print("|---|---|---:|---:|---:|---:|")
    for name, data in fixtures().items():
        for fmt in PACK:
            size, ms = measure(data, fmt)
            print(
                f"| {name} | {fmt} | {len(data)} | {size} | {1 - size / len(data):.2%} | {ms:.1f} |",
                flush=True,
            )
