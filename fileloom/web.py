import asyncio
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import LIMIT, catalog, convert, output_name

app = FastAPI(title="Fileloom")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
slots = asyncio.Semaphore(2)


@app.get("/")
def index():
    return HTMLResponse(
        Path(__file__).with_name("index.html").read_text(encoding="utf8")
    )


@app.get("/formats")
def formats():
    return catalog()


@app.post("/convert")
async def transform(
    request: Request,
    name: str = Query(max_length=255, min_length=1),
    target: str = Query(pattern="^[a-z0-9]+$"),
    quality: int = Query(82, ge=1, le=95),
):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Send application/octet-stream")
    if name in (".", "..") or any(c in name for c in "/\\\x00"):
        raise HTTPException(400, "Invalid filename")
    async with slots:
        data = bytearray()
        async for block in request.stream():
            if len(data) + len(block) > LIMIT:
                raise HTTPException(413, "Limit is 32 MiB")
            data.extend(block)
        try:
            result = await asyncio.to_thread(
                convert, name, bytes(data), target, quality
            )
        except ValueError as e:
            raise HTTPException(
                422,
                str(e),
                headers={"X-Fileloom-Error": getattr(e, "code", "invalid_input")},
            ) from None
        return Response(
            result,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + quote(output_name(name, target)),
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )
