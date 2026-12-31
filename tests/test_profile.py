import unittest

from backend.rules import CIVIL, COP, DOCTOR, MAFIA, Invalid
from backend.table import Table
from backend.view import snapshot


class Profile(unittest.TestCase):
    def setUp(self):
        self.table = Table()
        self.game = self.table.game
        self.links = []
        for i in range(4):
            packet = dict(cmd="join", name=f"Игрок {i}", avatar=i, wins=2, played=5)
            self.links.append(self.table.attach(packet, 0))
        for player, role in zip(self.game.living, (MAFIA, COP, DOCTOR, CIVIL)):
            player.role = role

    def send(self, player, cmd, **values):
        packet = dict(cmd=cmd, turn=self.game.turn, **values)
        self.table.dispatch(self.links[player-1], packet, 2)

    def test_join_without_invitation(self):
        for pid in self.game.players:
            self.assertNotIn("host", snapshot(self.game, pid, 1))
        self.assertEqual(len(self.game.living), 4)
        self.assertEqual(set(self.links[0].out.get_nowait()), {"session"})
        self.assertNotIn("code", snapshot(self.game, 1, 2))
        with self.assertRaises(Invalid):
            self.table.attach({"cmd": "create", "name": "Лев"}, 2)

    def test_leaderboard_and_edit(self):
        self.send(1, "profile", name="Арчи", avatar=10)
        view = snapshot(self.game, 2, 2)
        first = view["players"][0]
        self.assertEqual((first["wins"], first["played"]), (2, 5))
        self.assertEqual((first["name"], first["avatar"]), ("Арчи", 10))
        self.send(2, "profile", name="Борис", avatar=10)
        view = snapshot(self.game, 2, 2)
        self.assertEqual(view["portrait"], 10)
        self.assertNotEqual(view["players"][1]["avatar"], 10)
        with self.assertRaises(Invalid):
            self.send(3, "profile", name="Арчи", avatar=2)
        self.game.night(2)
        with self.assertRaises(Invalid):
            self.send(1, "profile", name="Другое имя", avatar=5)
        self.assertNotIn("wins", snapshot(self.game, 1, 3)["players"][0])

    def test_malformed_totals(self):
        for wins, played in [(True, 1), (-1, 1), (2, 1), (1, 0.5), (3, 10**18)]:
            with self.assertRaises(Invalid):
                self.table.attach(dict(cmd="join", name="Ник", played=played, wins=wins), 1)
        self.assertEqual(len(self.game.players), 4)

    def test_team_results_are_personal_and_survive_reconnection(self):
        self.game.players[4].alive = False
        self.game.open_vote()
        for pid in (1, 2, 3):
            self.send(pid, "vote", target=1)
        self.table.tick(12)
        self.assertNotIn("result", snapshot(self.game, 4, 12))
        self.table.detach(self.links[3], 12)
        self.send(1, "finish")
        town = snapshot(self.game, 4, 13)["result"]
        mafia = snapshot(self.game, 1, 13)["result"]
        self.assertEqual(town["id"], mafia["id"])
        self.assertTrue(town["won"])
        self.assertFalse(town["survived"])
        self.assertFalse(mafia["won"])
        self.assertTrue(all("result" not in row for row in snapshot(self.game, 2, 13)["players"]))
        self.send(2, "ready")
        self.assertEqual(self.game.phase, "end")
        self.table.attach(dict(cmd="resume", key=self.links[3].key), 14)
        self.assertEqual(snapshot(self.game, 4, 14)["result"], town)
        self.assertEqual(self.game.players[4].wins, 3)
        self.assertEqual(self.game.players[1].wins, 2)
        self.assertTrue(all(p.played == 6 for p in self.game.players.values()))

    def test_interrupted_game_does_not_count(self):
        self.game.discussion()
        self.table.detach(self.links[2], 2)
        for pid in (1, 2):
            self.send(pid, "cancel")
            self.assertEqual(self.game.phase, "day")
        self.send(4, "cancel")
        self.assertEqual(self.game.phase, "lobby")
        self.assertTrue(all(p.result is None and p.played == 5 for p in self.game.living))
