import argparse
import json
import sys
from pathlib import Path

from .core import LIMIT, catalog, convert, output_name


def process(path, target, quality=82):
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    result = convert(path.name, data, target, quality)
    dest = path.with_name(output_name(path.name, target))
    if dest == path:
        dest = path.with_stem(path.stem + ".converted")
    with dest.open("xb") as f:
        f.write(result)
    return {"file": dest.name, "before": len(data), "after": len(result)}


def serve(root):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("Fileloom")

    @server.tool()
    def formats() -> dict:
        """List valid routes, universal compression targets and byte limit."""
        return catalog()

    @server.tool()
    def transform(filename: str, target: str, quality: int = 82) -> dict:
        """Convert a file in the shared directory. Creates a sibling and never overwrites."""
        path = root / filename
        if path.name != filename or path.is_symlink() or not path.is_file():
            raise ValueError("Expected a regular file in the shared directory.")
        return process(path, target, quality)

    server.run()


def main():
    p = argparse.ArgumentParser(prog="fileloom")
    sub = p.add_subparsers(required=True, dest="cmd")
    sub.add_parser("formats")
    web = sub.add_parser("web")
    web.add_argument("--port", default=8765, type=int)
    m = sub.add_parser("mcp")
    m.add_argument("folder", type=Path)
    c = sub.add_parser("convert")
    c.add_argument("file", type=Path)
    c.add_argument("target")
    c.add_argument("--quality", type=int, default=82)
    a = p.parse_args()
    try:
        if a.cmd == "web":
            import uvicorn

            uvicorn.run("fileloom.web:app", host="127.0.0.1", port=a.port)
        elif a.cmd == "mcp":
            serve(a.folder.resolve(strict=True))
        else:
            print(
                json.dumps(
                    catalog()
                    if a.cmd == "formats"
                    else process(a.file, a.target, a.quality)
                )
            )
    except (ValueError, OSError) as e:
        print(
            json.dumps({"error": str(e), "code": getattr(e, "code", "file_error")}),
            file=sys.stderr,
        )
        sys.exit(1)
