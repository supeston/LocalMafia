import asyncio
import io
import json
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import qrcode
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from qrcode.image.svg import SvgPathImage

from .rooms import Invalid, clock, connect

log = logging.getLogger("mafia")
ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(_):
    task = asyncio.create_task(clock())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/invite/{code}")
def invite(code: str):
    if not (code == "home" or (len(code) == 5 and code.isascii() and code.isdigit())):
        return Response(status_code=404)
    url = os.environ.get("MAFIA_URL", "http://localhost:8000")
    if code != "home":
        url += "/?room=" + code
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


async def receive(ws, room, link):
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
            if not room.dispatch(link, data, now):
                await ws.close(1000)
                return
        except Invalid as exc:
            link.put({"error": str(exc)})
            log.debug("[%s] №%s · %s", room.game.code, link.pid, exc)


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
        room, link = connect(hello, time.monotonic())
    except Invalid as exc:
        await ws.send_json({"fatal": str(exc)})
        await ws.close(1008)
        return
    except (WebSocketDisconnect, asyncio.TimeoutError):
        return
    tasks = [asyncio.create_task(writer(ws, link)), asyncio.create_task(receive(ws, room, link))]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, OSError, asyncio.TimeoutError):
        log.debug("[%s] №%s · Соединение закрыто", room.game.code, link.pid)
    finally:
        room.detach(link, time.monotonic())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self' ws: wss:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="game")
