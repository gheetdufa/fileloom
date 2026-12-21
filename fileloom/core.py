"""Shared capability discovery and isolated execution."""

import shutil
import subprocess
import sys
from pathlib import Path


class ConversionError(ValueError):
    """A stable category and a public message safe to show in clients."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


LIMIT = 32 * 1024**2
PACK = ["zip", "gz", "bz2", "xz", "zst"]
IMAGES = ["png", "jpg", "webp", "avif", "bmp", "tiff", "gif"]
TABLES = ["csv", "tsv", "json", "jsonl", "xlsx"]
AUDIO = ["mp3", "wav", "flac", "ogg", "m4a"]
VIDEO = ["mp4", "webm", "mov", "mkv"]
ALIASES = {"jpeg": "jpg", "tif": "tiff", "ndjson": "jsonl"}


def catalog():
    groups = [
        (IMAGES, IMAGES + ["pdf"]),
        (TABLES, TABLES),
        (["docx", "pdf"], ["txt"]),
        (["txt", "md"], ["docx"]),
    ]
    if shutil.which("ffmpeg"):
        groups.extend([(AUDIO, AUDIO), (VIDEO, AUDIO + ["mp4", "webm"])])
    routes = {s: t for sources, t in groups for s in sources}
    routes.update({a: routes[b] for a, b in ALIASES.items()})
    routes.update({s: ["unpack"] for s in PACK})
    return dict(routes=routes, compress=PACK, max_bytes=LIMIT)


def extension(name):
    s = Path(name).suffix.lower()[1:]
    return ALIASES.get(s, s)


def output_name(name, target):
    name = Path(name).name
    if target == "unpack":
        return Path(name).stem if "." in Path(name).stem else Path(name).stem + ".bin"
    return (name if target in PACK else Path(name).stem) + "." + target


def convert(name, data, target, quality=82):
    src = extension(name)
    if len(data) > LIMIT or not 1 <= quality <= 95:
        raise ConversionError(
            "invalid_options", "Use files up to 32 MiB and quality 1–95."
        )
    if target not in catalog()["routes"].get(src, []) + PACK:
        raise ConversionError(
            "unsupported_route", "Unsupported conversion. Check formats."
        )
    try:
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "fileloom.worker",
                src if src in catalog()["routes"] else "bin",
                target,
                str(quality),
            ],
            input=data,
            capture_output=True,
            timeout=65,
        )
    except subprocess.TimeoutExpired:
        raise ConversionError("timeout", "Conversion timed out.") from None
    if p.returncode:
        if p.returncode == 2:
            code, _, message = (
                p.stderr.decode(errors="replace").strip().split("\n")[-1].partition("|")
            )
            if (
                code
                in {
                    "invalid_input",
                    "timeout",
                    "resource_limit",
                    "media_error",
                    "invalid_archive",
                    "invalid_image",
                    "invalid_table",
                }
                and message
            ):
                raise ConversionError(code, message)
        raise ConversionError(
            "worker_failed", "Conversion failed or exceeded resource limits."
        )
    return p.stdout
