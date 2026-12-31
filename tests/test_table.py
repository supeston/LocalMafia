import unittest

from backend.game import Invalid
from backend.table import Table, clean_name
from backend.rules import CIVIL, COP, DOCTOR, MAFIA, SEDUCTRESS


def join(table, i):
    return table.attach(dict(cmd="join", name=f"Игрок-{i}", avatar=0), 0)


class Tables(unittest.TestCase):
    def setUp(self):
        self.r = Table()
        self.g = self.r.game
        self.links = [join(self.r, i) for i in range(1, 8)]

    def night(self):
        for p, role in zip(self.g.living, [MAFIA, MAFIA, COP, DOCTOR, CIVIL, CIVIL, SEDUCTRESS]):
            p.role = role
        self.g.night(1)
        for link in self.links:
            while not link.out.empty():
                link.out.get_nowait()

    def send(self, pid, cmd, target=None, now=2, turn=None):
        self.r.dispatch(self.links[pid-1], dict(cmd=cmd, target=target, turn=turn or self.g.turn), now)

    def test_private_packets(self):
        self.night()
        self.send(1, "choose", 4)
        self.send(4, "choose", 3)
        self.send(3, "choose", 0)
        self.send(5, "choose", 1)
        self.assertEqual([l.out.qsize() for l in self.links], [1,1,1,1,1,0,0])
        ally = self.links[1].out.get_nowait()["state"]
        self.assertEqual(ally["team"], {1: 4, 2: None})
        self.assertNotIn("selfUsed", ally)
        self.assertNotIn("actions", ally)
        self.assertNotIn(self.links[0].key, str(ally))

    def test_stale_commands_and_replaced_connection(self):
        self.night()
        old = self.links[0]
        new = self.r.attach({"cmd": "resume", "key": old.key}, 2)
        self.assertEqual(new.pid, old.pid)
        self.r.detach(old, 3)
        self.assertTrue(self.g.players[1].online)
        with self.assertRaises(Invalid):
            self.send(1, "choose", 5)
        with self.assertRaises(Invalid):
            self.r.attach({"cmd": "resume", "key": "1"}, 3)
        with self.assertRaises(Invalid):
            self.send(3, "choose", 4, now=37)
        self.assertEqual(self.g.phase, "day")

    def test_constraints(self):
        with self.assertRaises(Invalid):
            self.send(2, "start")
        self.night()
        for pid, cmd, target in [(1, "choose", 2), (1, "choose", 0), (3, "choose", 3),
                                 (4, "choose", 99), (3, "choose", True), (1, "vote", 4),
                                 (6, "restart", None), (5, "choose", [4]), (7, "finish", None)]:
            with self.subTest(cmd=cmd, pid=pid):
                with self.assertRaises(Invalid):
                    self.send(pid, cmd, target)
        with self.assertRaises(Invalid):
            join(self.r, 8)
        with self.assertRaises(Invalid):
            self.send(1, "choose", 6, turn=self.g.turn-1)
        self.assertEqual(self.g.actions, {})

    def test_connections_and_independent_servers(self):
        other = Table()
        join(other, 1)
        self.assertEqual(len(other.game.players), 1)
        self.assertEqual(len(set(p.avatar for p in self.g.living)), 7)
        self.r.detach(self.links[0], 10)
        self.assertEqual(self.g.host, 2)
        self.r.tick(44)
        self.assertIn(1, self.g.players)
        self.r.tick(45)
        self.assertNotIn(1, self.g.players)
        self.send(2, "start", now=46)
        self.assertEqual(other.game.phase, "lobby")

    def test_input(self):
        self.assertEqual(clean_name(" Жан  Рено "), "Жан Рено")
        for bad in ["", "<b>", None, [], "А"*21, "   ", "\u202eА", "А\nБ", "🕵"]:
            with self.assertRaises(Invalid):
                clean_name(bad)
        with self.assertRaises(Invalid):
            join(self.r, 3)
