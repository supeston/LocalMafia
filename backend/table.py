import asyncio
import logging
import re
import secrets
import time
import unicodedata
from dataclasses import dataclass, field

from .game import Game
from .rules import Invalid
from .view import snapshot

log = logging.getLogger("mafia")


def clean_name(value):
    if not isinstance(value, str):
        raise Invalid("Введи имя.")
    name = unicodedata.normalize("NFKC", value).strip()
    if not re.fullmatch(r"[\w .ёЁ'’-]{1,20}", name) or not any(c.isalnum() for c in name):
        raise Invalid("Имя до 20 знаков. Используй буквы, цифры, дефис или точку.")
    return " ".join(name.split())


@dataclass
class Link:
    key: str
    pid: int
    out: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(16))
    offline: float | None = None

    def put(self, packet):
        if self.out.full():
            # Состояния полные. Первое сообщение с ключом не теряем.
            pending = [self.out.get_nowait() for _ in range(self.out.qsize())]
            for old in pending:
                if "session" in old:
                    self.out.put_nowait(old)
        self.out.put_nowait(packet)


class Table:
    """Команды и таймеры выполняются в одном цикле без await внутри ходов."""

    def __init__(self):
        self.game = Game()
        self.links = {}
        self.empty_since = None

    def broadcast(self, now, audience=None):
        for link in self.links.values():
            if link.offline is None and (audience is None or link.pid in audience):
                link.put({"state": snapshot(self.game, link.pid, now)})

    def attach(self, hello, now):
        g = self.game
        self.tick(now)
        if hello.get("cmd") == "resume":
            key = hello.get("key")
            old = self.links.get(key) if isinstance(key, str) else None
            if not old:
                raise Invalid("Место уже свободно. Войди заново.")
            old.put({"replaced": True})
            p = g.players[old.pid]
            p.online = True
        elif hello.get("cmd") == "join":
            wins, played = hello.get("wins", 0), hello.get("played", 0)
            if type(wins) is not int or type(played) is not int or not 0 <= wins <= played <= 1000000:
                raise Invalid("Некорректная статистика.")
            p = g.add(*identity(hello))
            p.wins, p.played = wins, played
            key = secrets.token_urlsafe(32)
        else:
            raise Invalid("Введи имя, чтобы сесть за стол.")
        self.empty_since = None
        link = self.links[key] = Link(key, p.id)
        g.elect()
        link.put({"session": key})
        self.broadcast(now)
        return link

    def detach(self, link, now, leave=False):
        if self.links.get(link.key) is not link:
            return
        g = self.game
        if leave and g.phase in ("lobby", "end"):
            del self.links[link.key]
            del g.players[link.pid]
        else:
            link.offline = now
            g.players[link.pid].online = False
        g.elect()
        if not any(p.online for p in g.players.values()):
            self.empty_since = now
        self.broadcast(now)

    def dispatch(self, link, message, now):
        if self.links.get(link.key) is not link or link.offline is not None:
            raise Invalid("Сеанс закрыт.")
        self.tick(now)
        g = self.game
        if type(message.get("turn")) is not int or message["turn"] != g.turn:
            raise Invalid("Этап уже сменился.")
        cmd = message.get("cmd")
        if cmd == "leave" and g.phase in ("lobby", "end"):
            self.detach(link, now, True)
            return False
        if cmd == "profile":
            g.identify(g.players[link.pid], *identity(message))
            self.broadcast(now)
            return True
        target = message.get("target")
        if target is not None and type(target) is not int:
            raise Invalid("Неверная цель.")
        audience = g.act(link.pid, cmd, target, now)
        self.broadcast(now, audience)
        return True

    def tick(self, now):
        if self.empty_since is not None and now - self.empty_since >= 3600:
            self.game = Game()
            self.links.clear()
            self.empty_since = None
            return
        changed = self.game.expire(now)
        if self.game.phase == "lobby":
            for key, link in list(self.links.items()):
                if link.offline is not None and now - link.offline >= 35:
                    del self.links[key]
                    del self.game.players[link.pid]
                    changed = True
        if not self.links and self.game.phase != "lobby":
            self.game.reset()
        if changed:
            self.game.elect()
            self.broadcast(now)


def identity(message):
    avatar = message.get("avatar", 0)
    if type(avatar) is not int or not 0 <= avatar < 12:
        raise Invalid("Выбери портрет.")
    return clean_name(message.get("name")), avatar


async def clock(table):
    while True:
        table.tick(time.monotonic())
        await asyncio.sleep(0.15)
