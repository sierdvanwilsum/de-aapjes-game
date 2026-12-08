import unittest
from unittest.mock import patch

from data import FORTUNE_OPTIONS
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
        self.game.advance()
        self.game.advance()
        self.game.submit(self.b["token"], c["id"], 1)
        self.game.submit(self.c["token"], c["id"], 3)
        self.game.submit(self.a["token"], c["id"], 0)
        self.assertEqual(c["phase"], "active")
        self.game.submit(self.a["token"], c["id"], "use-joker")
        with self.assertRaises(ValueError):
            self.game.submit(self.a["token"], c["id"], "use-joker")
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
        self.assertEqual(c["wheel"]["players"][0], self.a["id"])
        with patch("engine.random.choices", return_value=[8]):
            self.game.host_action("wheel_spin", payload)
        c["wheel"]["attempts"][-1]["reveal_at"] = now() - 1
        self.game.host_action("wheel_next", payload)
        with patch("engine.random.randrange", return_value=0):
            for _ in range(2):
                self.game.host_action("wheel_spin", payload)
                with self.assertRaises(ValueError):
                    self.game.host_action("wheel_next", payload)
                c["wheel"]["attempts"][-1]["reveal_at"] = now() - 1
                self.game.host_action("wheel_next", payload)
        self.assertTrue(c["wheel"]["done"])
        self.assertEqual(len(self.game.s["history"][-1]["results"]["wheel_attempts"]), 3)

    def test_fortune_odds_and_atomic_target_effects(self):
        self.assertEqual(sum(option[1] for option in FORTUNE_OPTIONS), 200)
        self.assertEqual(FORTUNE_OPTIONS[4][1], 0)
        for index, expected in ((6, (5, 0)), (7, (3, 0)), (0, (5, 2))):
            with self.subTest(index=index):
                game = Game(initial_state=self.game.s)
                game.start_round("perfect20")
                game.host_action("skip", {})
                c = game.s["current"]
                c["wheel"] = game._wheel([self.a["id"]], fortune_first=True, opened=True)
                game.player(self.b["token"])["budget"] = 2
                payload = {"round_id": c["id"]}
                with patch("engine.random.choices", return_value=[index]) as draw:
                    game.host_action("wheel_spin", payload)
                self.assertEqual(draw.call_args.kwargs["weights"], [item[1] for item in FORTUNE_OPTIONS])
                attempt = c["wheel"]["attempts"][0]
                self.assertEqual(attempt["reveal_at"] - attempt["start_at"], 10)
                self.assertNotIn("my_wheel", game.public_state(self.a["token"])["current"])
                attempt["reveal_at"] = now() - 1
                game.tick()
                target = {**payload, "attempt_id": attempt["id"], "target": self.b["id"]}
                if index in (6, 7):
                    game.host_action("wheel_target", target)
                game = Game(initial_state=game.s)
                game.tick()
                self.assertEqual((game.player(self.a["token"])["budget"], game.player(self.b["token"])["budget"]), expected)
                self.assertIn("my_wheel", game.public_state(self.a["token"])["current"])
                self.assertNotIn("my_wheel", game.public_state(self.b["token"])["current"])
                if index in (6, 7):
                    with self.assertRaises(ValueError):
                        game.host_action("wheel_target", target)

    def test_old_doom_slots_become_capped_losses_once_at_reveal(self):
        game = self.game
        game.start_round("perfect20")
        game.host_action("skip", {})
        c = game.s["current"]
        old_options = ["🦌 Jägermeister", "🃏 Vrijstelling", "🌶️ Mystery smaakchallenge"]
        game.s["schema_version"] = 10
        game.s["settings"]["wheel"] = old_options[:]
        c["wheel"] = game._wheel([p["id"] for p in (self.a, self.b)], opened=True)
        game = Game(initial_state=game.s)
        c = game.s["current"]
        self.assertEqual(c["wheel"]["options"], ["🦌 Jägermeister", "-2 biedslokken", "-1 biedslok"])
        self.assertEqual(c["wheel"]["options"], game.s["settings"]["wheel"])
        game.player(self.a["token"])["budget"] = 1
        for slot, person, initial, remaining in ((1, self.a, 1, 0), (2, self.b, 3, 2)):
            payload = {"round_id": c["id"]}
            with patch("engine.random.randrange", return_value=slot):
                game.host_action("wheel_spin", payload)
            attempt = c["wheel"]["attempts"][-1]
            self.assertEqual(game.player(person["token"])["budget"], initial)
            attempt["reveal_at"] = now() - 1
            game.tick()
            game = Game(initial_state=game.s)
            game.tick()
            c = game.s["current"]
            view = game.public_state(person["token"])
            self.assertEqual(game.player(person["token"])["budget"], remaining)
            self.assertEqual(view["current"]["my_wheel"]["budget_change"]["winner_after"], remaining)
            game.host_action("wheel_next", payload)

    def test_joker_is_rejected_after_bid_deadline(self):
        self.a["joker"] = True
        self.game.start_round("auction")
        for _ in range(3):
            self.game.advance()
        c = self.game.s["current"]
        c["ends_at"] = now() - .01
        with self.assertRaises(ValueError):
            self.game.submit(self.a["token"], c["id"], "use-joker")
        self.assertTrue(self.a["joker"])
        self.assertNotIn(self.a["id"], c.get("exempt", []))

    def test_singalong_failure_opens_doom_without_penalty(self):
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
        self.assertEqual(self.game.player(self.a["token"])["budget"], 3)
        self.assertTrue(c["wheel"]["open"])
        self.assertEqual(c["wheel"]["players"], [self.a["id"]])
        self.assertFalse(c["wheel"]["fortune_first"])
        self.assertTrue(any("René Le Blanc" in award["title"] for award in self.game.awards()))
        with self.assertRaises(ValueError):
            self.game.host_action("singalong_result", {**payload, "verdict": "fail"})
