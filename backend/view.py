from .game import LABELS
from .rules import DOCTOR, MAFIA, tally, valid_target


def snapshot(game, pid, now):
    me = game.players[pid]
    voting = game.phase == "vote"
    night = game.phase == "night" and me.alive
    family = me.role == MAFIA and me.alive
    players = []
    team = {}
    targets = []
    for p in game.players.values():
        ally = family and p.role == MAFIA
        card = dict(id=p.id, name=p.name, avatar=p.avatar, alive=p.alive, online=p.online)
        if game.phase in ("lobby", "end"):
            card.update(wins=p.wins, played=p.played)
        if p.id == pid or not p.alive or not me.alive or ally or game.phase == "end":
            card["role"] = p.role
        if night and ally and p.alive:
            team[p.id] = game.actions.get(p.id)
        if night and valid_target(me, p, game.self_used):
            targets.append(p.id)
        players.append(card)
    totals, leaders = tally(game.players, game.votes)
    state = dict(portrait=me.portrait, turn=game.turn, phase=game.phase, title=LABELS[game.phase],
                 me=pid, players=players, round=game.round,
                 left=None if game.until is None else max(0, game.until - now),
                 speaker=game.queue[0] if game.queue else None, winner=game.winner,
                 ready=list(game.ready), news=game.news, history=game.history)
    if game.can_cancel():
        state["cancelVotes"] = list(game.cancel_votes)
    if me.result and game.in_lobby:
        state["result"] = me.result
    if night:
        state.update(choice=game.actions.get(pid), targets=targets, team=team)
        if me.role == DOCTOR:
            state["selfUsed"] = game.self_used
    if game.phase == "day":
        state["needed"] = len(game.participants) // 2 + 1
    if voting:
        state["expected"] = len(game.participants.union(game.votes))
        state.update(votes=game.votes.copy(), totals=totals, leaders=leaders, spent=game.spent)
    return state
