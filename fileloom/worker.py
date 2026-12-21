import bz2
import csv
import gzip
import io
import json
import lzma
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .core import IMAGES, LIMIT, PACK, TABLES, VIDEO


def archive(data, src, dst):
    import zstandard as z

    fmt = src if dst == "unpack" else dst
    if dst != "unpack":
        if fmt == "zip":
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as f:
                f.writestr("payload." + src, data)
            return out.getvalue()
        return {
            "gz": lambda b: gzip.compress(b, mtime=0),
            "xz": lzma.compress,
            "bz2": bz2.compress,
            "zst": z.ZstdCompressor(level=9).compress,
        }[fmt](data)
    stream = io.BytesIO(data)
    if fmt == "zip":
        with zipfile.ZipFile(stream) as f:
            if len(f.infolist()) != 1 or f.infolist()[0].is_dir():
                raise InputError("Choose a single-file ZIP.")
            with f.open(f.infolist()[0]) as entry:
                return entry.read(LIMIT + 1)
    if fmt == "zst":
        if z.frame_content_size(data) > LIMIT:
            raise InputError("Expanded file exceeds 32 MiB.")
        return z.ZstdDecompressor(max_window_size=32768).decompress(
            data, max_output_size=LIMIT + 1, allow_extra_data=False
        )
    with {"gz": gzip.open, "xz": lzma.open, "bz2": bz2.open}[fmt](stream, "rb") as f:
        return f.read(LIMIT + 1)


def picture(stream, dst, q):
    from PIL import Image, ImageOps

    im = Image.open(
        stream, formats=["JPEG", "PNG", "WEBP", "AVIF", "BMP", "TIFF", "GIF"]
    )
    if getattr(im, "n_frames", 1) != 1 or im.width * im.height > 24000000:
        raise InputError("Choose a single frame up to 24 megapixels.")
    im = ImageOps.exif_transpose(im).convert("RGBA")
    im.info.clear()
    if dst in ("jpg", "pdf", "bmp"):
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A"))
        im = bg
    out = io.BytesIO()
    im.save(
        out, format="JPEG" if dst == "jpg" else dst.upper(), quality=q, optimize=True
    )
    return out.getvalue()


def table(stream, src, dst):
    from openpyxl import Workbook, load_workbook
    from openpyxl.cell import WriteOnlyCell

    if src == "xlsx":
        book = load_workbook(stream, read_only=True, data_only=True)
        rows = book.worksheets[0].values
    elif src in ("json", "jsonl"):
        text = stream.read().decode("utf-8-sig")
        records = (
            json.loads(text)
            if src == "json"
            else [json.loads(s) for s in text.splitlines() if s.strip()]
        )
        if (
            not isinstance(records, list)
            or not records
            or not all(
                isinstance(r, dict)
                and r.keys() == records[0].keys()
                and all(not isinstance(v, (dict, list)) for v in r.values())
                for r in records
            )
        ):
            raise InputError(
                "Use a nonempty array of flat records with identical keys."
            )
        keys = list(records[0])
        rows = [keys] + [[r[k] for k in keys] for r in records]
    else:
        rows = csv.reader(
            io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""),
            delimiter="," if src == "csv" else "\t",
            strict=True,
        )
    rows = iter(rows)
    keys = [str(k) if k is not None else "" for k in next(rows, [])]
    if not keys or not all(keys) or len(set(keys)) != len(keys):
        raise InputError("Use unique nonempty column names.")
    values = list(rows)
    if any(len(row) != len(keys) for row in values):
        raise InputError("Inconsistent column count.")
    if dst in ("json", "jsonl"):
        records = [dict(zip(keys, r)) for r in values]

        def dump(v):
            return json.dumps(
                v,
                ensure_ascii=False,
                default=str,
                allow_nan=False,
                separators=(",", ":"),
            )

        return (
            dump(records) if dst == "json" else "".join(dump(r) + "\n" for r in records)
        ).encode()
    if dst == "xlsx":
        book = Workbook(write_only=True)
        sheet = book.create_sheet()
        for row in [keys, *values]:
            cells = []
            for v in row:
                cell = WriteOnlyCell(sheet, value=v)
                if isinstance(v, str):
                    if len(v) > 32767:
                        raise InputError("Cell too long for Excel.")
                    cell.data_type = "s"
                cells.append(cell)
            sheet.append(cells)
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()
    out = io.StringIO(newline="")
    csv.writer(out, delimiter="," if dst == "csv" else "\t").writerows([keys, *values])
    return out.getvalue().encode()


def media(data, dst, q):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / ("out." + dst)
        args = (
            [
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-c:v",
                "libx264" if dst == "mp4" else "libvpx-vp9",
                "-crf",
                str(45 - q // 4),
                "-pix_fmt",
                "yuv420p",
            ]
            if dst in VIDEO
            else ["-map", "0:a:0"]
        )
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "pipe",
            "-format_whitelist",
            "mov,matroska,webm,ogg,mp3,wav,flac",
            "-threads",
            "2",
            "-i",
            "pipe:0",
            *args,
            "-map_metadata",
            "-1",
            "-threads",
            "2",
            str(path),
        ]
        subprocess.run(
            cmd, input=data, check=True, timeout=55, stderr=subprocess.DEVNULL
        )
        return path.read_bytes()


def run(data, src, dst, q):
    if dst in PACK + ["unpack"]:
        return archive(data, src, dst)
    f = io.BytesIO(data)
    if src in IMAGES:
        return picture(f, dst, q)
    if src in TABLES:
        return table(f, src, dst)
    if src == "pdf":
        from pypdf import PdfReader

        text = "\n\n".join(p.extract_text() for p in PdfReader(f).pages)
        if not text.strip():
            raise InputError("No embedded text found. Scans need OCR.")
        return text.encode()
    if src in ("txt", "md", "docx"):
        from docx import Document

        if dst == "txt":
            return "\n".join(p.text for p in Document(f).paragraphs).encode()
        doc = Document()
        for line in data.decode("utf-8-sig").splitlines():
            doc.add_paragraph(line)
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    return media(data, dst, q)


class InputError(ValueError):
    """Only literal messages from this module may be exposed."""


def describe_error(exc, src, dst):
    if isinstance(exc, InputError):
        return "invalid_input", str(exc)
    if isinstance(exc, subprocess.TimeoutExpired):
        return "timeout", "Media conversion timed out. Try a shorter clip."
    if isinstance(exc, MemoryError):
        return "resource_limit", "Memory limit reached. Try a smaller file."
    if isinstance(exc, subprocess.CalledProcessError):
        return (
            "media_error",
            "Check input streams, pipe compatibility and installed FFmpeg codecs.",
        )
    if dst == "unpack":
        return (
            "invalid_archive",
            "Check the archive for corruption, encryption or unsupported compression.",
        )
    if src in IMAGES:
        return (
            "invalid_image",
            "Check image content, dimensions and codec availability.",
        )
    if src in TABLES:
        return "invalid_table", "Check the table format and UTF-8 text encoding."
    return "invalid_input", "Check file contents, format and size."


if __name__ == "__main__":
    if sys.platform == "linux":
        import os
        import resource

        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        for key, n in [
            (resource.RLIMIT_AS, 1536 * 1024**2),
            (resource.RLIMIT_CPU, 60),
            (resource.RLIMIT_FSIZE, LIMIT),
        ]:
            resource.setrlimit(key, (n, n))
    try:
        result = run(sys.stdin.buffer.read(), *sys.argv[1:3], int(sys.argv[3]))
        if len(result) > LIMIT:
            raise InputError("Output exceeds 32 MiB.")
        sys.stdout.buffer.write(result)
    except Exception as e:
        code, message = describe_error(e, sys.argv[1], sys.argv[2])
        print(f"{code}|{message}", file=sys.stderr)
        sys.exit(2)
