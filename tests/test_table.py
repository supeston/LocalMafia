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
        self.assertEqual(len(self.g.living), 7)
        self.assertFalse(self.g.players[1].online)
        self.r.tick(44)
        self.assertIn(1, self.g.players)
        self.r.tick(45)
        self.assertNotIn(1, self.g.players)
        for pid in range(2, 8):
            self.send(pid, "ready", now=46)
        self.assertEqual(self.g.phase, "intro")
        self.assertEqual(other.game.phase, "lobby")

    def test_equal_controls_for_every_seat(self):
        for pid in self.g.players:
            with self.assertRaises(Invalid):
                self.send(pid, "start")
        self.g.discussion()
        for pid in self.g.players:
            for cmd in ("advance", "restart", "cancel"):
                with self.assertRaises(Invalid):
                    self.send(pid, cmd)
        self.assertEqual(self.g.phase, "day")

    def test_consent_is_idempotent_and_revocable(self):
        for pid in range(1, 7):
            self.send(pid, "ready")
        self.send(2, "ready")
        self.assertEqual(len(self.g.ready), 6)
        self.send(3, "unready")
        self.send(7, "ready")
        self.assertEqual(self.g.phase, "lobby")
        turn = self.g.turn
        self.send(3, "ready")
        self.assertEqual(self.g.phase, "intro")
        with self.assertRaises(Invalid):
            self.send(3, "ready", turn=turn)

    def test_small_group_and_departure(self):
        for pid in range(7, 2, -1):
            self.send(pid, "leave")
        with self.assertRaises(Invalid):
            self.send(1, "ready")
        self.links[2] = join(self.r, 3)
        self.links[3] = join(self.r, 4)
        for pid in (1, 2, 3):
            self.send(pid, "ready")
        self.assertEqual(self.g.phase, "lobby")
        self.send(4, "leave")
        self.assertEqual(self.g.phase, "intro")
        self.assertEqual(len(self.g.living), 3)

    def test_disconnect_drops_consent_and_offline_seat_expires(self):
        self.send(1, "ready")
        self.r.detach(self.links[0], 5)
        self.assertNotIn(1, self.g.ready)
        for pid in range(2, 8):
            self.send(pid, "ready", now=6)
        self.r.tick(39)
        self.assertEqual(self.g.phase, "lobby")
        self.r.tick(40)
        self.assertEqual(self.g.phase, "intro")
        self.assertEqual(len(self.g.living), 6)

    def test_day_votes_do_not_allow_unilateral_cancellation(self):
        self.g.open_vote()
        self.r.detach(self.links[4], 1)
        self.send(1, "cancel")
        self.assertEqual(self.g.phase, "vote")
        self.send(1, "stay")
        self.assertFalse(self.g.cancel_votes)
        self.send(1, "cancel")
        self.r.attach(dict(cmd="resume", key=self.links[4].key), 3)
        self.assertFalse(self.g.cancel_votes)
        with self.assertRaises(Invalid):
            self.send(2, "cancel", now=4)

    def test_offline_voter_returns_during_final(self):
        self.g.open_vote()
        self.r.detach(self.links[6], 1)
        for pid in range(1, 7):
            self.send(pid, "vote", 1)
        self.r.tick(35.99)
        self.assertIsNone(self.g.until)
        self.r.tick(36)
        self.assertEqual(self.g.until, 46)
        self.links[6] = self.r.attach(dict(cmd="resume", key=self.links[6].key), 44)
        self.send(7, "vote", 2, now=45)
        self.assertEqual(self.g.votes[7], 2)
        self.assertEqual(self.g.until, 46)
        self.r.tick(46)
        self.assertEqual(self.g.queue, [1])

    def test_offline_tie_and_last_online_vote(self):
        self.g.open_vote()
        self.r.detach(self.links[6], 1)
        for pid in range(1, 6):
            self.send(pid, "vote", 1 if pid <= 3 else 2)
        self.r.tick(36)
        self.assertIsNone(self.g.until)
        self.send(6, "vote", 2, now=37)
        self.assertIsNone(self.g.until)
        self.send(6, "vote", 1, now=38)
        self.assertEqual(self.g.until, 48)
        self.r.tick(48)
        self.assertEqual(self.g.queue, [1])

    def test_cast_vote_survives_disconnect(self):
        self.g.open_vote()
        self.send(7, "vote", 2)
        self.r.detach(self.links[6], 3)
        self.r.tick(38)
        for pid in range(1, 7):
            self.send(pid, "vote", 1 if pid <= 3 else 2, now=39)
        self.assertEqual(self.g.votes[7], 2)
        self.assertEqual(self.g.until, 49)
        self.r.tick(49)
        self.assertEqual(self.g.queue, [2])

    def test_return_before_grace_requires_vote(self):
        self.g.open_vote()
        self.r.detach(self.links[6], 1)
        for pid in range(1, 7):
            self.send(pid, "vote", 1)
        self.links[6] = self.r.attach(dict(cmd="resume", key=self.links[6].key), 35)
        self.r.tick(40)
        self.assertIsNone(self.g.until)
        self.send(7, "vote", 2, now=41)
        self.assertEqual(self.g.until, 51)

    def test_offline_night_and_discussion(self):
        self.night()
        for link in self.links[3:]:
            self.r.detach(link, 2)
        self.r.tick(35)
        self.assertEqual(self.g.phase, "day")
        self.send(1, "ready", now=36)
        self.send(2, "ready", now=36)
        self.assertEqual(self.g.phase, "day")
        self.r.tick(37)
        self.assertEqual(self.g.phase, "vote")

    def test_input(self):
        self.assertEqual(clean_name(" Жан  Рено "), "Жан Рено")
        for bad in ["", "<b>", None, [], "А"*21, "   ", "\u202eА", "А\nБ", "🕵"]:
            with self.assertRaises(Invalid):
                clean_name(bad)
        with self.assertRaises(Invalid):
            join(self.r, 3)
