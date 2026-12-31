import asyncio
import io
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import qrcode
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from qrcode.image.svg import SvgPathImage

from .table import Invalid, Table, clock

log = logging.getLogger("mafia")
ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(_):
    app.state.table = Table()
    app.state.instance = secrets.token_hex(16)
    task = asyncio.create_task(clock(app.state.table))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


app.state.address = "http://localhost:8000"
app.state.stable = None


@app.get("/network")
async def network():
    return JSONResponse({"instance": app.state.instance, "stable": app.state.stable,
                         "address": app.state.address},
                        headers={"Access-Control-Allow-Origin": app.state.address,
                                 "Cache-Control": "no-store"})


@app.get("/invite")
def invite():
    url = app.state.address
    output = io.BytesIO()
    qrcode.make(url, image_factory=SvgPathImage).save(output)
    return Response(output.getvalue(), media_type="image/svg+xml")


async def read(ws):
    packet = await ws.receive()
    if packet["type"] == "websocket.disconnect":
        raise WebSocketDisconnect()
    raw = packet.get("text")
    if not raw or len(raw) > 1024:
        raise Invalid("Неверный формат сообщения.")
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise Invalid("Неверный формат сообщения.") from exc
    if not isinstance(obj, dict):
        raise Invalid("Неверный формат сообщения.")
    return obj


async def writer(ws, link):
    while True:
        packet = await link.out.get()
        await asyncio.wait_for(ws.send_json(packet), 5)
        if "replaced" in packet:
            await ws.close(4001)
            return


async def receive(ws, table, link):
    credits, last = 30.0, time.monotonic()
    while True:
        try:
            data = await read(ws)
            now = time.monotonic()
            credits = min(30, credits + 8 * (now - last)) - 1
            last = now
            if credits < 0:
                await ws.close(1008)
                return
            if not table.dispatch(link, data, now):
                await ws.close(1000)
                return
        except Invalid as exc:
            link.put({"error": str(exc)})
            log.debug("№%s · %s", link.pid, exc)


@app.websocket("/ws")
async def socket_endpoint(ws: WebSocket):
    origin = ws.headers.get("origin")
    host = ws.headers.get("host")
    if origin and origin not in (f"http://{host}", f"https://{host}"):
        await ws.close(1008)
        return
    await ws.accept()
    try:
        hello = await asyncio.wait_for(read(ws), 10)
        table = app.state.table
        link = table.attach(hello, time.monotonic())
    except Invalid as exc:
        await ws.send_json({"fatal": str(exc)})
        await ws.close(1008)
        return
    except (WebSocketDisconnect, asyncio.TimeoutError):
        return
    tasks = [asyncio.create_task(writer(ws, link)), asyncio.create_task(receive(ws, table, link))]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, OSError, asyncio.TimeoutError):
        log.debug("№%s · Соединение закрыто", link.pid)
    finally:
        table.detach(link, time.monotonic())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-cache")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self' http://localmafia.local:* ws: wss:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="game")
