import unittest
from collections import Counter
from itertools import product

from backend.game import Game, FINAL, INTRO, NIGHT, WORDS
from backend.rules import CIVIL, COP, DOCTOR, MAFIA, SEDUCTRESS, Invalid, deal, resolve, victory
from backend.view import snapshot


def make(*roles):
    g = Game()
    for i, role in enumerate(roles):
        g.add(f"Гость {i+1}", i % 12).role = role
    g.round = 1
    return g


class Rules(unittest.TestCase):
    def test_distribution(self):
        with self.assertRaises(Invalid):
            deal(2)
        for n in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 40, 128):
            with self.subTest(n=n):
                deck = deal(n)
                self.assertEqual(len(deck), n)
                mafia = 1 if n <= 6 else 2 if n <= 9 else 3
                if n == 3:
                    self.assertIn(Counter(deck), [Counter([MAFIA, CIVIL, r]) for r in (COP, DOCTOR)])
                else:
                    self.assertCountEqual(deck, [MAFIA]*mafia + [COP, DOCTOR, SEDUCTRESS]
                                          + [CIVIL]*(n-mafia-3))

    def test_win(self):
        cases = [
            ((MAFIA, MAFIA, CIVIL, CIVIL), ""),
            ((MAFIA, MAFIA, SEDUCTRESS), MAFIA),
            ((MAFIA, CIVIL), MAFIA),
            ((MAFIA, SEDUCTRESS), ""),
            ((MAFIA, COP), ""),
            ((MAFIA, DOCTOR), ""),
            ((DOCTOR, CIVIL), "Город"),
            ((MAFIA,), MAFIA),
        ]
        for roles, winner in cases:
            self.assertEqual(victory(make(*roles).living), winner)

    def test_all_night_combinations(self):
        people = make(MAFIA, MAFIA, COP, DOCTOR, SEDUCTRESS, CIVIL).living
        for a, b, cop, doc in product([None, 3, 4, 5, 6], [None, 3, 4, 5, 6],
                                       [None, 0, 1, 2, 4, 5, 6], [None, 1, 2, 3, 4, 5, 6]):
            actions = {1: a, 2: b, 3: cop, 4: doc, 5: 2, 6: 1}
            dead, report, used = resolve(people, actions)
            victims = set()
            if a == b and a:
                victims.add(a)
            if cop:
                victims.add(cop if cop in (1, 2) else 3)
            self.assertEqual(set(dead), victims - {doc}, actions)
            self.assertEqual(len(dead), len(set(dead)))
            self.assertEqual(used, doc == 4)
            events = dict(report)
            self.assertEqual("save" in events, doc in victims)
            self.assertEqual("shot" in events, bool(cop))
            if "save" in events:
                self.assertNotIn("Гость", events["save"])

    def test_doctor_repeat_self_once(self):
        g = make(MAFIA, DOCTOR, SEDUCTRESS, COP, CIVIL)
        for target in (3, 3, 2):
            g.night(10)
            g.act(1, "choose", target, 20)
            g.act(2, "choose", 2, 20)
            g.act(2, "choose", target, 21)
            self.assertFalse(g.expire(40))
            with self.assertRaises(Invalid):
                g.act(1, "choose", 4, 40.1)
            g.expire(44)
            self.assertEqual(g.phase, "day")
            self.assertTrue(all(p.alive for p in g.players.values()))
            self.assertTrue(any(e["kind"] == "save" for e in g.news))
        g.night(60)
        with self.assertRaises(Invalid):
            g.act(2, "choose", 2, 65)
        self.assertNotIn(2, snapshot(g, 2, 65)["targets"])
        g.act(2, "choose", 1, 66)

    def test_acquaintance_and_ready(self):
        g = make(*([""]*7))
        for pid in range(1, 8):
            g.act(pid, "ready", None, 100)
        self.assertEqual(g.phase, "intro")
        for p in g.living:
            with self.assertRaises(Invalid):
                g.act(p.id, "choose", 2, 102)
        g.expire(100+INTRO)
        self.assertEqual(g.phase, "day")
        self.assertEqual(len(g.living), 7)
        self.assertFalse(g.expire(100000))
        for i in (1, 2, 3):
            g.act(i, "ready", None, 100001)
        self.assertEqual(g.phase, "day")
        g.act(4, "ready", None, 100001)
        self.assertEqual(g.phase, "vote")

    def test_vote_tie_nonrenewable(self):
        g = make(MAFIA, COP, DOCTOR, SEDUCTRESS, CIVIL)
        g.open_vote()
        for i, target in enumerate([2, 1, 1, 2, 1], 1):
            g.act(i, "vote", target, 10)
        s = snapshot(g, 1, 10)
        self.assertEqual(s["totals"], {1: 3, 2: 3})
        self.assertIsNone(g.until)
        self.assertFalse(g.expire(100))
        with self.assertRaises(Invalid):
            g.act(4, "vote", 0, 100)
        g.act(1, "vote", 3, 100)
        self.assertEqual(g.until, 100 + FINAL)
        g.act(1, "vote", 1, 103)
        self.assertEqual(g.until, 110)
        g.act(1, "vote", 2, 109)
        g.expire(111)
        self.assertTrue(g.spent)
        self.assertEqual(g.phase, "vote")
        g.act(2, "vote", 3, 120)
        self.assertEqual(g.phase, "words")
        self.assertEqual(g.queue, [2])
        self.assertEqual(g.history[-1]["totals"], {1: 2, 2: 3, 3: 1})
        self.assertEqual(g.history[-1]["votes"][4], 2)

    def test_two_last_words_and_privacy(self):
        g = make(MAFIA, MAFIA, COP, DOCTOR, SEDUCTRESS, CIVIL, CIVIL)
        g.night(0)
        self.assertLessEqual(g.wake, NIGHT+3.5)
        self.assertGreaterEqual(g.wake, NIGHT+1.5)
        for pid, target in ((1, 6), (2, 6), (3, 1), (4, 4), (5, 2), (6, 3)):
            g.act(pid, "choose", target, 10)
        for pid in range(1, 8):
            view = snapshot(g, pid, 11)
            visible = {p["id"] for p in view["players"] if "role" in p}
            self.assertEqual(visible, {1, 2} if pid < 3 else {pid})
            self.assertEqual(view["team"], {1: 6, 2: 6} if pid < 3 else {})
            self.assertTrue(all("choice" not in p for p in view["players"]))
        g.expire(35)
        self.assertEqual(g.queue, [1, 6])
        self.assertEqual(g.until, 35+WORDS)
        self.assertTrue(all("role" in p for p in snapshot(g, 1, 35)["players"]))
        visible = {p["id"] for p in snapshot(g, 7, 35)["players"] if "role" in p}
        self.assertEqual(visible, {1, 6, 7})
        with self.assertRaises(Invalid):
            g.act(6, "finish", None, 36)
        g.act(1, "finish", None, 37)
        self.assertEqual(g.queue, [6])
        self.assertEqual(g.until, 67)
        g.expire(67)
        self.assertEqual(g.phase, "day")
        with self.assertRaises(Invalid):
            g.act(6, "ready", None, 68)

    def test_unanimous_rematch(self):
        g = make(MAFIA, DOCTOR, COP, SEDUCTRESS)
        g.open_vote()
        for pid in range(1, 5):
            g.act(pid, "vote", 1, 0)
        g.expire(10)
        g.act(1, "finish", None, 11)
        self.assertEqual(g.winner, "Город")
        with self.assertRaises(Invalid):
            g.act(1, "restart", None, 15)
        for pid in (2, 3, 4):
            g.act(pid, "ready", None, 15)
        self.assertFalse(g.expire(200))
        self.assertEqual(g.phase, "end")
        self.assertEqual(g.ready, {2, 3, 4})
        g.act(1, "ready", None, 210)
        self.assertFalse(g.winner or g.actions or g.votes or g.queue or g.self_used or g.ready)
        self.assertEqual([e["kind"] for e in g.history], ["intro"])
        self.assertTrue(all(p.alive and p.role for p in g.players.values()))
        self.assertEqual(g.round, 1)
        self.assertEqual(g.phase, "intro")
