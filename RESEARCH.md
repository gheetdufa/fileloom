# Conversion engineering notes

The selection criteria are recoverability, fidelity, resource usage and installation cost. The capability map separates opaque compression from conversion that needs a decoder.

* [Pillow formats](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) and [ImageOps](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html) describe codec-specific settings and orientation. Apply orientation before dropping metadata. A quality number is encoder-specific. Do not promise a byte target without encoding and measuring. Reject animations to avoid silently losing frames.
* [FFmpeg stream selection](https://ffmpeg.org/ffmpeg.html#Stream-selection) explains automatic selection. Explicit maps make extraction predictable. The [protocol whitelist](https://ffmpeg.org/ffmpeg-protocols.html) lets us restrict reads to pipes. This trades seekability for narrower file access. Future seekable input should run in isolation. Codec availability varies by build.
* [pypdf extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) explains why scans and visual reading order are difficult. OCR needs a separate opt-in pipeline. Large page streams also justify worker limits.
* [openpyxl optimized modes](https://openpyxl.readthedocs.io/en/stable/optimized.html) reduce workbook overhead. The current rectangularity check still materializes rows. For larger files, validate incrementally and enforce cell budgets. Preserve leading zeros in delimited fields and write literal spreadsheet strings.
* [Python ZIP guidance](https://docs.python.org/3/library/zipfile.html#decompression-pitfalls), [Zstandard decoding](https://python-zstandard.readthedocs.io/en/latest/decompressor.html) and [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) inform separate input and expansion limits. Never use a ZIP member path as a destination. Check advertised Zstandard size before allocating and limit unknown-size frames. Resource limits do not isolate parsers from the host.
* [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/) support multipart spooling. A single raw stream simplifies curl and browser clients and allows counting bytes as they arrive. [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) provides stdio tools. A dedicated shared directory keeps binary payloads out of model context. The project pins the v1 API.

## Evaluation plan

For compression, compare encoded bytes, elapsed time and equality after decoding on both repetitive and already-compressed inputs. For lossy images, compare dimensions, alpha and perceptual error separately. For tables, test quoted separators, nulls, Unicode and formula-like strings. For documents, compare extraction against manually checked text. Media tests should inspect duration and stream counts as well as container signatures. Avoid extrapolating small synthetic results to real workloads.

## Compression baseline

Run `uv run python -m benchmarks.compression` from the checkout. Each row reports the median of three independent compression calls including worker startup. Each result was unpacked and compared byte for byte. This sample used Linux x86-64, Python 3.12.15 and the locked dependencies. Timings vary with load.

| Fixture | Format | Input B | Output B | Saved | Encode ms |
|---|---|---:|---:|---:|---:|
| logs | zip | 1076890 | 73118 | 93.21% | 67.6 |
| logs | gz | 1076890 | 73016 | 93.22% | 77.1 |
| logs | bz2 | 1076890 | 43575 | 95.95% | 130.6 |
| logs | xz | 1076890 | 11892 | 98.90% | 394.9 |
| logs | zst | 1076890 | 20367 | 98.11% | 73.5 |
| gzip logs | zip | 73016 | 5332 | 92.70% | 46.9 |
| gzip logs | gz | 73016 | 5230 | 92.84% | 46.5 |
| gzip logs | bz2 | 73016 | 5816 | 92.03% | 67.0 |
| gzip logs | xz | 73016 | 4368 | 94.02% | 58.4 |
| gzip logs | zst | 73016 | 4943 | 93.23% | 48.6 |
| random | zip | 1048576 | 1049016 | -0.04% | 81.2 |
| random | gz | 1048576 | 1048914 | -0.03% | 81.5 |
| random | bz2 | 1048576 | 1053606 | -0.48% | 241.2 |
| random | xz | 1048576 | 1048688 | -0.01% | 366.5 |
| random | zst | 1048576 | 1048609 | -0.00% | 53.8 |

On these highly repetitive synthetic logs, XZ produced the smallest output. Zstandard took about a fifth of the time and still saved over 98%. The first gzip pass left repeating patterns in this particular synthetic stream. All five formats expanded the random fixture. A displayed saving of −0.00% reflects rounding. Compare exact bytes before recommending compression. These fixtures do not represent photographs, video or real production logs.
