# Fileloom

Local file conversion and compression with one engine behind a drag-and-drop web app, command line, HTTP API and stdio MCP server. MIT licensed. Early preview for trusted local files.

## Start

Install [uv](https://docs.astral.sh/uv/) and optionally FFmpeg on your PATH for media. Python 3.11+.

```sh
uvx --from git+https://github.com/gheetdufa/fileloom.git fileloom web
```

Open http://127.0.0.1:8765. Drop a file, pick the output and download. Compress creates a lossless archive. To shrink an image and keep it viewable, choose Convert and adjust JPEG, WebP or AVIF quality. Results may grow.

For a local checkout run `uv sync --locked` then `uv run fileloom web`. Alternatively install with `pip install .` inside a virtual environment.

## Agents

```sh
fileloom formats
fileloom convert image.png webp --quality 78
fileloom convert logs.csv zst
curl --fail -H 'Content-Type: application/octet-stream' --data-binary @logs.csv \
  'http://127.0.0.1:8765/convert?name=logs.csv&target=json' -o logs.json
```

CLI writes a new sibling, reports byte counts as JSON and refuses collisions. Same-format conversions insert .converted before the extension. HTTP accepts raw bytes and returns bytes. GET /formats lists extension routes and universal compression targets. POST /convert accepts name, target and optional quality (1–95, default 82). Errors use non-2xx responses.

Add this entry to a compatible MCP client after creating an empty dedicated folder. Replace both absolute paths with your own.

```json
{"mcpServers":{"fileloom":{"command":"/path/to/fileloom/.venv/bin/fileloom","args":["mcp","/path/to/shared"]}}}
```

Call formats then transform with e.g. `{"filename":"logs.csv","target":"jsonl"}`. Only direct regular files are accepted. Treat the whole shared directory as accessible to your agent. Do not share secrets or use a directory writable by untrusted parties.

## Coverage and limits

| Input | Output and tradeoffs |
|---|---|
| Any bytes | ZIP, GZip, XZ, BZip2, Zstandard. Use unpack on a single-file archive. ZIP stores a generic payload name. Keep the original suffix before the archive suffix for recovery. |
| PNG, JPEG, WebP, AVIF, TIFF, GIF, BMP | Same set plus PDF. Single frame up to 24 MP, 8-bit rendering, metadata stripped. White background for opaque formats. |
| CSV, TSV, JSON, JSONL, XLSX | Convert among flat tables with unique nonempty headers. UTF-8 text. CSV values stay strings. XLSX reads first sheet cached values only. Types, formulas, styling and null distinctions can be lost. Treat CSV formula cells as untrusted when opening in spreadsheets. |
| PDF, DOCX | TXT from embedded text or document paragraphs. No OCR, layout or table guarantees. |
| TXT, Markdown | DOCX with literal paragraphs. |
| MP3, WAV, FLAC, OGG, M4A | Transcode audio with FFmpeg. |
| MP4, WebM, MOV, MKV | MP4, WebM or audio extraction. First streams only. Requires pipe-readable inputs and installed codecs. Some MOV/MP4 files require seeking. |

32 MiB per input and output. Conversions use subprocesses with timeouts and extra resource limits on Linux. Keep the service on loopback. No authentication or sandbox. Do not expose to a network or process hostile inputs. Temporary files may be used. Keep originals and verify results before deleting anything.

Run `uv run pytest` to contribute. Include a focused test and document any fidelity loss. See [research](RESEARCH.md) and [the incremental plan](ROADMAP.md).

Conversion failures provide a CLI JSON code and HTTP X-Fileloom-Error header. Categories include unsupported_route, invalid_options, invalid_input, invalid_archive, invalid_image, invalid_table, timeout, media_error, resource_limit and worker_failed. Request validation and file system failures are separate.
