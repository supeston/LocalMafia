from collections import Counter
from dataclasses import dataclass
from secrets import SystemRandom

MAFIA = "Мафия"
DOCTOR = "Доктор"
COP = "Комиссар"
CIVIL = "Мирный"
SEDUCTRESS = "Обольстительница"
RNG = SystemRandom()


class Invalid(ValueError):
    """Ошибка, которую можно показать игроку."""


@dataclass
class Player:
    id: int
    name: str
    avatar: int
    role: str = ""
    alive: bool = True
    online: bool = True
    portrait: int = 0
    wins: int = 0
    played: int = 0
    result: dict | None = None


def deal(count):
    if count < 3:
        raise Invalid("Нужно хотя бы три игрока.")
    roles = [MAFIA] * (1 + (count >= 7) + (count >= 10))
    roles.extend([RNG.choice([COP, DOCTOR])] if count == 3 else [COP, DOCTOR, SEDUCTRESS])
    roles.extend([CIVIL] * (count - len(roles)))
    RNG.shuffle(roles)
    return roles


def victory(living):
    roles = Counter(p.role for p in living)
    if not roles[MAFIA]:
        return "Город"
    if roles[MAFIA] * 2 > len(living) or roles == Counter([MAFIA, CIVIL]):
        return MAFIA
    return ""


def tally(players, votes):
    totals = Counter()
    for voter, target in votes.items():
        totals[target] += 2 if players[voter].role == SEDUCTRESS else 1
    lead = max(totals.values(), default=0)
    return dict(totals), [pid for pid, n in totals.items() if n == lead]


def valid_target(actor, target, self_used):
    if not actor.alive or not target.alive:
        return False
    if actor.role == MAFIA:
        return target.role != MAFIA
    if actor.role == DOCTOR:
        return actor != target or not self_used
    return actor != target


def resolve(living, actions):
    mafia = [actions.get(p.id) for p in living if p.role == MAFIA]
    doctor = next((p.id for p in living if p.role == DOCTOR), None)
    cop = next((p.id for p in living if p.role == COP), None)
    shield, shot = actions.get(doctor), actions.get(cop)
    victims = set()
    report = []
    if mafia and mafia[0] and len(set(mafia)) == 1:
        victims.add(mafia[0])
    else:
        report.append(("miss", "Мафия промахнулась."))
    if shot:
        hit = any(p.id == shot and p.role == MAFIA for p in living)
        victims.add(shot if hit else cop)
        line = "Комиссар попал в мафию." if hit else "Комиссар ошибся и попал под ответный удар."
        report.append(("shot", line))
    elif cop:
        report.append(("quiet", "Комиссар не стрелял."))
    if shield in victims:
        victims.remove(shield)
        report.append(("save", "Было нападение. Доктор спас одного игрока."))
    # Порядок мест за столом не выдаёт причину гибели.
    dead = [p.id for p in living if p.id in victims]
    if not dead:
        report.append(("quiet", "Все остались живы."))
    return dead, report, doctor is not None and shield == doctor
