import unittest
from unittest.mock import patch

from data import schedule
from engine import Game, now


class PracticalRounds(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.a, self.b, self.c = [self.game.join(self.game.s["room"], name) for name in "ABC"]

    def test_mystery_duel_then_joker_immunity(self):
        self.game.s["counts"]["auction"] = 1
        self.game.start_round("auction")
        c = self.game.s["current"]
        self.assertTrue(c["content"]["mystery"])
        self.assertIsNone(c["ends_at"])
        self.game.advance()
        self.game.advance()
        for p, bid in zip((self.a, self.b, self.c), (2, 2, 1)):
            self.game.submit(p["token"], c["id"], bid)
        self.assertEqual(c["phase"], "tie_reveal")
        self.game.advance()
        c["prepare_until"] = now() - 1
        self.game.host_action("start_duel", {})
        delay = c["go_at"] - now()
        self.assertTrue(9.9 <= delay <= 20)
        with self.assertRaisesRegex(ValueError, "Wacht op groen"):
            self.game.submit(self.a["token"], c["id"], 280)
        c["go_at"] = now() - 1
        self.game.submit(self.a["token"], c["id"], 280)
        self.game.submit(self.b["token"], c["id"], 320)
        self.assertEqual(c["results"]["winner"], self.a["id"])
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [1, 3, 3])
        self.game = Game(initial_state=self.game.s)
        self.game.start_round("auction")
        c = self.game.s["current"]
        self.game.submit(self.a["token"], c["id"], "use-joker")
        with self.assertRaises(ValueError):
            self.game.submit(self.a["token"], c["id"], "use-joker")
        self.game.advance()
        self.game.advance()
        self.game.submit(self.b["token"], c["id"], 1)
        self.game.submit(self.c["token"], c["id"], 3)
        self.assertEqual(c["results"]["loser"], self.b["id"])
        self.assertNotIn(self.a["id"], c["results"]["bids"])
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [1, 3, 0])
        self.assertFalse(self.game.player(self.a["token"])["joker"])

    def test_geo_draft_survives_reload_and_locks_at_deadline(self):
        self.game.start_round("geo")
        for _ in range(3):
            self.game.advance()
        c = self.game.s["current"]
        correct = {axis: c["content"][axis] for axis in ("lat", "lng")}
        wrong = {"lat": 0, "lng": 0}
        self.game.submit(self.a["token"], c["id"], correct, draft_revision=10)
        self.game.submit(self.a["token"], c["id"], wrong, draft_revision=9)
        self.game.submit(self.b["token"], c["id"], wrong, draft_revision=20)
        self.game.submit(self.b["token"], c["id"], correct)
        with self.assertRaises(ValueError):
            self.game.submit(self.b["token"], c["id"], wrong, draft_revision=21)
        self.game = Game(initial_state=self.game.s)
        c = self.game.s["current"]
        self.assertEqual(self.game.public_state(self.a["token"])["current"]["my_draft"]["value"], correct)
        self.assertNotIn("my_draft", self.game.public_state(self.c["token"])["current"])
        c["ends_at"] = now() - 1
        self.game.tick()
        detail = c["results"]["detail"]
        self.assertEqual([detail[p["id"]]["km"] for p in (self.a, self.b)], [0, 0])
        self.assertTrue(detail[self.c["id"]]["timeout"])

    def test_memory_deadline_then_wheel_both_players(self):
        self.game.start_round("memory")
        self.game.advance()
        self.game.advance()
        c = self.game.s["current"]
        self.assertEqual(c["memory_view"], 120)
        self.assertEqual(c["ends_at"] - c["started_at"], 200)
        c["started_at"] = now() - 121
        self.game.submit(self.a["token"], c["id"], ["Lowlands"], draft_revision=1)
        self.game.submit(self.a["token"], c["id"], ["Lowlands", "Mallorca", "Lowlands"], draft_revision=2)
        self.assertEqual(c["phase"], "active")
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["results"]["detail"][self.a["id"]]["count"], 2)
        payload = {"round_id": c["id"]}
        self.game.host_action("wheel_open", payload)
        self.assertNotIn(self.a["id"], c["wheel"]["players"])
        with patch("engine.random.randrange", return_value=0):
            for _ in range(2):
                self.game.host_action("wheel_spin", payload)
                with self.assertRaises(ValueError):
                    self.game.host_action("wheel_next", payload)
                c["wheel"]["attempts"][-1]["reveal_at"] = now() - 1
                self.game.host_action("wheel_next", payload)
        self.assertTrue(c["wheel"]["done"])
        self.assertEqual(len(self.game.s["history"][-1]["results"]["wheel_attempts"]), 2)

    def test_singalong_penalty_is_capped_and_recorded_once(self):
        self.game.s["counts"]["auction"] = 3
        self.game.start_round("auction")
        self.game.advance()
        self.game.advance()
        c = self.game.s["current"]
        for p, bid in zip((self.a, self.b, self.c), (0, 1, 2)):
            self.game.submit(p["token"], c["id"], bid)
        payload = {"round_id": c["id"]}
        self.game.host_action("singalong_start", payload)
        c["singalong_started"] = now() - 21
        self.game.host_action("singalong_result", {**payload, "verdict": "fail"})
        self.assertEqual(self.game.player(self.a["token"])["budget"], 0)
        self.assertEqual(self.game.s["history"][-1]["results"]["singalong"]["penalty"], 3)
        self.assertTrue(any("René Le Blanc" in award["title"] for award in self.game.awards()))
        with self.assertRaises(ValueError):
            self.game.host_action("singalong_result", {**payload, "verdict": "fail"})
