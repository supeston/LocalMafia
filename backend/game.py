import logging
from secrets import SystemRandom, token_hex

from .rules import COP, MAFIA, Invalid, Player, deal, resolve, tally, valid_target, victory

log = logging.getLogger("mafia")
rng = SystemRandom()
INTRO, NIGHT, FINAL, WORDS = 15, 30, 10, 30
LABELS = dict(lobby="Сбор игроков", intro="Знакомство", day="Обсуждение",
              vote="Голосование", night="Ночь", words="Последнее слово", end="Итоги")


class Game:
    """Синхронный автомат партии. Время передаёт сервер."""

    def __init__(self):
        self.players = {}
        self.absent = set()
        self.next_id = 1
        self.turn = 0
        self.reset()

    @property
    def in_lobby(self):
        return self.phase in ("lobby", "end")

    @property
    def living(self):
        return [p for p in self.players.values() if p.alive]

    def reset(self):
        self.history = []
        self.round = 0
        self.winner = ""
        self.self_used = False
        self.queue = []
        self.next_phase = ""
        self.news = []
        for p in self.players.values():
            p.role = ""
            p.alive = True
        self.enter("lobby")

    def enter(self, phase, deadline=None):
        self.phase = phase
        self.turn += 1
        self.until = deadline
        self.wake = deadline
        self.ready = set()
        self.cancel_votes = set()
        self.votes = {}
        self.actions = {}
        self.spent = False
        log.info("%s", LABELS[phase])

    def add(self, name, avatar):
        if not self.in_lobby:
            raise Invalid("Партия уже идёт. Дождись следующей.")
        player = Player(self.next_id, name, avatar)
        self.identify(player, name, avatar)
        self.players[player.id] = player
        self.next_id += 1
        log.info("За столом %d", len(self.players))
        return player

    def identify(self, player, name, avatar):
        if not self.in_lobby:
            raise Invalid("Профиль можно изменить до начала партии.")
        others = [p for p in self.players.values() if p.id != player.id]
        if any(p.name.casefold() == name.casefold() for p in others):
            raise Invalid("Такое имя уже занято.")
        counts = [sum(p.avatar == i for p in others) for i in range(12)]
        player.name = name
        player.portrait = avatar
        player.avatar = avatar if counts[avatar] == min(counts) else counts.index(min(counts))

    def remove(self, pid, now):
        if not self.in_lobby:
            raise Invalid("Партия уже началась.")
        self.ready.discard(pid)
        del self.players[pid]
        if not self.players:
            self.reset()
        else:
            self.deal_if_ready(now)

    def note(self, kind, text, **data):
        event = dict(round=self.round, time="Ночь" if self.phase in ("night", "intro") else "День",
                     kind=kind, text=text, **data)
        self.history.append(event)
        self.news.append(event)
        log.info("%s", text)

    def deal_if_ready(self, now):
        if not self.in_lobby or len(self.players) < 3 or self.ready != self.players.keys():
            return
        if not all(p.online for p in self.players.values()):
            return
        if self.phase == "end":
            self.reset()
        for p, role in zip(self.players.values(), deal(len(self.players))):
            p.role = role
        self.round = 1
        self.enter("intro", now + INTRO)
        self.note("intro", "Первая ночь. Мафия знакомится. Город в безопасности.")

    def discussion(self):
        self.enter("day")

    def open_vote(self):
        self.news = []
        self.enter("vote")

    def vote(self, actor, target, now):
        if not target or not target.alive:
            raise Invalid("Выбери живого игрока.")
        self.votes[actor.id] = target.id
        log.debug("Голос №%s → №%s", actor.id, target.id)
        self.check_progress(now)

    @property
    def participants(self):
        return {p.id for p in self.living if p.id not in self.absent}

    def check_progress(self, now):
        if self.phase == "day":
            if len(self.ready) > len(self.participants) // 2:
                self.open_vote()
        elif self.phase == "vote" and self.until is None:
            active = self.participants
            if not active or not active.issubset(self.votes):
                return
            _, leaders = tally(self.players, self.votes)
            if len(leaders) != 1:
                return
            if self.spent:
                self.execute(leaders[0], now)
            else:
                self.until = self.wake = now + FINAL

    def execute(self, pid, now):
        self.news = []
        totals, _ = tally(self.players, self.votes)
        self.note("execute", f"Казнь. {self.players[pid].name} — {self.players[pid].role}.",
                  votes=self.votes.copy(), totals=totals,
                  names={i: self.players[i].name for i in self.votes})
        self.eliminate([pid], "night", now)

    def night(self, now):
        self.news = []
        self.round += 1
        self.enter("night", now + NIGHT)
        # Фиксированный срок выбора, затем независимая от ходов пауза.
        self.wake += rng.uniform(1.5, 3.5)

    def dawn(self, now):
        dead, report, used = resolve(self.living, self.actions)
        self.self_used |= used
        log.info("Мафия завершила ход")
        for p in self.living:
            if p.id in self.actions:
                log.debug("Ночь %s · №%s (%s) → %s",
                          self.round, p.id, p.role, self.actions[p.id] or "пропуск")
        for kind, text in report:
            self.note(kind, text)
        for pid in dead:
            p = self.players[pid]
            self.note("death", f"Погибает {p.name} — {p.role}.")
        self.eliminate(dead, "day", now)

    def eliminate(self, ids, after, now):
        for pid in ids:
            self.players[pid].alive = False
        self.queue = list(ids)
        self.next_phase = after
        self.proceed(now)

    def proceed(self, now):
        if self.queue:
            self.enter("words", now + WORDS)
            return
        self.winner = victory(self.living)
        if self.winner:
            self.enter("end")
            match = token_hex(16)
            for p in self.players.values():
                won = (p.role == MAFIA) == (self.winner == MAFIA)
                p.played += 1
                p.wins += int(won)
                p.result = dict(id=match, role=p.role, won=won, survived=p.alive)
            log.info("Победа · %s", self.winner)
        elif self.next_phase == "night":
            self.night(now)
        else:
            self.discussion()

    def finish_words(self, now):
        self.queue.pop(0)
        self.proceed(now)

    def expire(self, now):
        if self.wake is None or now < self.wake:
            return False
        if self.phase == "intro":
            self.discussion()
        elif self.phase == "night":
            self.dawn(now)
        elif self.phase == "words":
            self.finish_words(now)
        elif self.phase == "vote":
            _, leaders = tally(self.players, self.votes)
            self.until = self.wake = None
            self.spent = True
            if len(leaders) == 1:
                self.execute(leaders[0], now)
        return True

    def can_cancel(self):
        return (self.phase in ("day", "vote") and any(not p.online for p in self.living)
                and sum(p.online for p in self.players.values()) >= 2)

    def set_ready(self, pid, cmd):
        if cmd == "ready":
            self.ready.add(pid)
        else:
            self.ready.discard(pid)

    def act(self, pid, cmd, target_id, now):
        p = self.players[pid]
        t = self.players.get(target_id)
        if cmd in ("ready", "unready") and self.in_lobby:
            if cmd == "ready" and len(self.players) < 3:
                raise Invalid("Для игры нужно хотя бы трое.")
            self.set_ready(pid, cmd)
            self.deal_if_ready(now)
        elif cmd in ("cancel", "stay") and self.can_cancel():
            if cmd == "cancel":
                self.cancel_votes.add(pid)
            else:
                self.cancel_votes.discard(pid)
            if self.cancel_votes == {a.id for a in self.players.values() if a.online}:
                self.reset()
        elif cmd == "finish" and self.queue and self.queue[0] == pid:
            self.finish_words(now)
        elif not p.alive:
            raise Invalid("Ты наблюдаешь за игрой.")
        elif cmd in ("ready", "unready") and self.phase == "day":
            self.set_ready(pid, cmd)
            self.check_progress(now)
        elif cmd == "vote" and self.phase == "vote":
            self.vote(p, t, now)
        elif cmd == "choose" and self.phase == "night" and now < self.until:
            if not (target_id == 0 and p.role == COP) and not (
                t and valid_target(p, t, self.self_used)
            ):
                raise Invalid("Выбери другую цель.")
            self.actions[pid] = target_id
            if p.role == MAFIA:
                return {a.id for a in self.living if a.role == MAFIA}
            return {pid}
        else:
            raise Invalid("Сейчас это действие недоступно.")
        return None
