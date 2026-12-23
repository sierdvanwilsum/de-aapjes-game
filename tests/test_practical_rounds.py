import unittest
from unittest.mock import patch

from data import DRINKS, FORTUNE_OPTIONS, MYSTERY_OPTIONS, WHEEL_OPTIONS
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
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [2, 4, 4])
        self.game = Game(initial_state=self.game.s)
        self.game.s["counts"]["auction"] = 3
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
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [2, 4, 1])
        self.assertFalse(self.game.player(self.a["token"])["joker"])

    def mystery_spin(self, index):
        game = self.game
        game.s["counts"]["auction"] = 2
        game.start_round("auction")
        c = game.s["current"]
        for token in ("", self.a["token"]):
            self.assertNotIn("mystery_wheel", game.public_state(token)["current"]["content"])
        game.advance()
        game.advance()
        with self.assertRaises(ValueError):
            game.use_joker(self.a["token"], c["id"])
        budget = self.a["budget"]
        for player, bid in zip((self.a, self.b, self.c), (2, 1, 0)):
            game.submit(player["token"], c["id"], bid)
        self.assertEqual(self.a["budget"], budget - 2)
        self.assertFalse(self.a.get("joker"))
        payload = {"round_id": c["id"]}
        game.host_action("wheel_open", payload)
        with patch("engine.random.choices", return_value=[index]):
            game.host_action("wheel_spin", payload)
        attempt = c["wheel"]["attempts"][-1]
        attempt["reveal_at"] = now() - 1
        game.tick()
        return c, payload, attempt

    def test_bank_heist_then_bidding_and_recovery(self):
        self.b["budget"] = 1
        self.c["budget"] = 0
        c, payload, attempt = self.mystery_spin(0)
        game = Game(initial_state=self.game.s)
        game.tick()
        self.assertEqual([p["budget"] for p in game.s["players"]], [6, -1, -2])
        game.host_action("wheel_next", payload)
        game.start_round("auction")
        game.advance()
        game.advance()
        c = game.s["current"]
        with self.assertRaises(ValueError):
            game.submit(self.b["token"], c["id"], 1)
        for p, bid in zip((self.a, self.b, self.c), (1, 0, 0)):
            game.submit(p["token"], c["id"], bid)
        self.assertEqual(c["phase"], "tie_reveal")
        game._finish_auction(c, self.b["id"])
        game.start_round("perfect20")
        game.advance()
        game.advance()
        c = game.s["current"]
        c["started_at"] = now() - 30
        for p, seconds in zip((self.a, self.b, self.c), (22,20,21)):
            game.submit(p["token"], c["id"], seconds)
        self.assertEqual(game.player(self.b["token"])["budget"], 7)

    def test_half_after_payment_once(self):
        self.a["budget"] = 11
        self.mystery_spin(2)
        loaded = Game(initial_state=self.game.s)
        loaded.tick()
        self.assertEqual(loaded.player(self.a["token"])["budget"], 5)

    def test_weighted_shot_and_return(self):
        self.game.s["settings"]["quizmaster"] = self.b["id"]
        c, payload, parent = self.mystery_spin(5)
        parent["reveal_at"] = now() - 4
        game = Game(initial_state=self.game.s)
        game.tick()
        c = game.s["current"]
        self.assertEqual(c["wheel"]["shot_pending"]["player"], self.b["id"])
        self.assertEqual(len(c["wheel"]["attempts"]), 1)
        self.assertEqual(game.s["drink_stock"], {})
        with self.assertRaises(ValueError):
            game.host_action("wheel_next", {**payload, "attempt_id": parent["id"]})
        game.host_action("wheel_spin", {**payload, "attempt_id": parent["id"]})
        child = c["wheel"]["attempts"][-1]
        self.assertEqual((child["kind"],child["player"]), ("shot", self.b["id"]))
        self.assertEqual(child["parent"],parent["id"])
        self.assertNotIn("my_wheel", game.public_state(self.b["token"])["current"])
        child["reveal_at"] = now() - 1
        game.tick()
        self.assertEqual(game.public_state(self.b["token"])["current"]["my_wheel"]["id"], child["id"])
        self.assertNotIn("my_wheel", game.public_state(self.c["token"])["current"])
        game.host_action("wheel_next", {**payload,"attempt_id":child["id"]})
        self.assertTrue(c["wheel"]["done"])
        with self.assertRaises(ValueError):
            game.host_action("wheel_next", payload)
        self.assertEqual(len(game.s["history"][-1]["results"]["wheel_attempts"]), 2)

    def test_shot_transitions_for_fortune_and_doom(self):
        for fortune in (True, False):
            with self.subTest(fortune=fortune):
                game = Game(initial_state=self.game.s)
                game.start_round("perfect20")
                game.host_action("skip", {})
                c = game.s["current"]
                c["wheel"] = game._wheel([self.a["id"], self.b["id"]], fortune_index=0 if fortune else None, opened=True)
                payload = {"round_id": c["id"]}
                entries = game._wheel_entries(c["wheel"])
                self.assertAlmostEqual(sum(e[1] for e in entries), 100)
                with patch("engine.random.choices", return_value=[len(entries)-1]):
                    game.host_action("wheel_spin", payload)
                parent = c["wheel"]["attempts"][-1]
                parent["reveal_at"] = now() - 4
                game.tick()
                game.tick()
                self.assertEqual(c["wheel"]["shot_pending"]["parent"], parent["id"])
                game.host_action("wheel_spin", {**payload, "attempt_id": parent["id"]})
                child = c["wheel"]["attempts"][-1]
                self.assertEqual((child["kind"],child["player"]), ("shot",self.a["id"]))
                child["reveal_at"] = now() - 1
                game.host_action("wheel_next", {**payload,"attempt_id":child["id"]})
                self.assertEqual(c["wheel"]["index"], 1)
                self.assertEqual(len(c["wheel"]["attempts"]), 2)

    def test_shot_stock_shrinks_across_wheels_and_sessions(self):
        game = self.game
        game.start_round("perfect20")
        game.host_action("skip", {})
        c = game.s["current"]
        payload = {"round_id": c["id"]}
        self.assertEqual(len({d["image"] for d in DRINKS}), 12)
        drinks = DRINKS
        for pick in range(7):
            wheel = c["wheel"] = game._wheel([self.a["id"]], fortune_index=0 if pick % 2 == 0 else None, opened=True)
            wheel["mystery"] = pick in (2, 5)
            with patch("engine.random.choices", return_value=[len(game._wheel_entries(wheel)) - 1]):
                game.host_action("wheel_spin", payload)
            parent = wheel["attempts"][-1]
            parent["reveal_at"] = now() - 4
            with patch("engine.random.choices", return_value=[0]) as choice:
                game.tick()
                game.tick()
                choice.assert_not_called()
                game.host_action("wheel_spin", {**payload, "attempt_id": parent["id"]})
            choice.assert_called_once()
            self.assertEqual(choice.call_args.kwargs["weights"], [d["weight"] for d in drinks[pick:]])
            restored = Game(initial_state=game.s)
            child = restored.s["current"]["wheel"]["attempts"][-1]
            self.assertEqual(child["images"], [d["image"] for d in drinks[pick:]])
            self.assertEqual(child["labels"], [d["name"] for d in drinks[pick:]])
            with self.assertRaises(ValueError):
                restored.host_action("wheel_spin", payload)
            child["reveal_at"] = now() - 1
            restored.tick()
            self.assertEqual(restored.public_state(self.a["token"])["current"]["my_wheel"]["drink_id"], drinks[pick]["id"])
            self.assertNotIn("my_wheel", restored.public_state(self.b["token"])["current"])
            restored.host_action("wheel_next", {**payload, "attempt_id": child["id"]})
            game, c = restored, restored.s["current"]

        inventory = game.public_state(game.s["host_token"])["admin"]["drink_inventory"]
        self.assertEqual([d["remaining"] for d in inventory], [0]*6 + [None]*6)
        self.assertEqual([d["selected"] for d in inventory], [1]*7 + [0]*5)
        update = {"id": drinks[0]["id"], "available": True, "selected": 1, "session_id": game.s["session_id"]}
        game.host_action("drink_stock", update)
        revision = game.s["revision"]
        game.host_action("drink_stock", update)
        self.assertEqual(game.s["revision"], revision)
        self.assertEqual(game.s["drink_stock"][update["id"]], {"selected": 1, "remaining": 1})
        game.host_action("drink_stock", {**update, "id": DRINKS[-1]["id"], "available": False, "selected": 0})
        self.assertEqual(game.s["drink_stock"][DRINKS[-1]["id"]]["remaining"], 0)

        game.host_action("start_christmas", {})
        self.assertEqual(game.s["drink_stock"], {})
        self.assertEqual(game.s["settings"]["drinks"], DRINKS)
        self.assertEqual(game.s["mode"], "live")
        with self.assertRaises(ValueError):
            game.host_action("drink_stock", update)

    def test_doom_and_shot_share_drink_stock(self):
        game = self.game
        drinks = DRINKS
        game.start_round("perfect20")
        game.host_action("skip", {})
        c = game.s["current"]
        c["wheel"] = game._wheel([p["id"] for p in (self.a, self.b, self.c)], opened=True)

        def spin(g, label):
            current = g.s["current"]
            wheel = current["wheel"]
            entries = g._wheel_entries(wheel)
            self.assertAlmostEqual(sum(entry[1] for entry in entries), 100)
            self.assertEqual([entry[1] for entry in entries[-2:]], [10, 10])
            beer = [entry[1] for entry in entries if entry[0].startswith("La Trappe")]
            self.assertTrue(all(weight > 100 / len(entries) for weight in beer))
            index = next(i for i, entry in enumerate(entries) if entry[0] == label)
            with patch("engine.random.choices", return_value=[index]):
                g.host_action("wheel_spin", {"round_id": current["id"]})
            return wheel["attempts"][-1]

        payload = {"round_id": c["id"]}
        view = game.public_state()["current"]["wheel"]
        self.assertEqual([image for image in view["images"] if image], [d["image"] for d in drinks])
        self.assertEqual(len(view["labels"]), 18)
        flugel = next(drink for drink in drinks if drink["id"] == "flugel")
        attempt = spin(game, flugel["name"])
        self.assertEqual(attempt["images"][attempt["index"]], flugel["image"])
        game = Game(initial_state=game.s)
        attempt = game.s["current"]["wheel"]["attempts"][-1]
        with self.assertRaises(ValueError):
            game.host_action("wheel_spin", payload)
        attempt["reveal_at"] = now() - 1
        game.tick()
        game.host_action("wheel_next", {**payload, "attempt_id": attempt["id"]})

        parent = spin(game, "Zelf aan het Shotjesrad draaien")
        parent["reveal_at"] = now() - 4
        game.tick()
        with patch("engine.random.choices", return_value=[0]):
            game.host_action("wheel_spin", {**payload, "attempt_id": parent["id"]})
        child = game.s["current"]["wheel"]["attempts"][-1]
        self.assertEqual(child["labels"], [d["name"] for d in drinks if d != flugel])
        self.assertEqual(child["drink_id"], drinks[0]["id"])
        child["reveal_at"] = now() - 1
        game.tick()
        game.host_action("wheel_next", {**payload, "attempt_id": child["id"]})

        view = game.public_state()["current"]["wheel"]
        self.assertEqual(len(view["labels"]), 16)
        self.assertEqual([image for image in view["images"] if image], [d["image"] for d in drinks[1:] if d != flugel])
        spin(game, drinks[1]["name"])
        self.assertEqual(game.s["drink_stock"], {
            drink["id"]: {"remaining": 0, "selected": 1} for drink in [*drinks[:2], flugel]
        })

    def test_drinks_catalog_migration_and_decorative_slots(self):
        self.assertEqual(sum(row[1] for row in MYSTERY_OPTIONS), 100)
        self.assertEqual(MYSTERY_OPTIONS[1][1], 0)
        self.game.s["schema_version"] = 12
        self.game.s["settings"]["drinks"] = [{"name": "Kersenmix", "weight": 100, "image": ""}]
        self.game.s["settings"]["quizmaster"] = self.a["id"]
        game = Game(initial_state=self.game.s)
        self.assertEqual(game.s["settings"]["drinks"], DRINKS)
        self.assertEqual(game.s["settings"]["quizmaster"], self.a["id"])

    def test_latrappes_restock_in_existing_session_without_resetting_other_drinks(self):
        old = self.game.s
        old["schema_version"] = 17
        old["drink_stock"] = {
            "la-trappe-tripel": {"selected": 1, "remaining": 0},
            "jack-daniels-mini": {"selected": 1, "remaining": 0},
        }
        game = Game(initial_state=old)
        rows = {d["id"]: d for d in game._drink_inventory()}
        self.assertNotIn("la-trappe-dubbel", rows)
        self.assertEqual(rows["la-trappe-bockbier"]["remaining"], 1)
        self.assertEqual(rows["la-trappe-tripel"]["remaining"], 1)
        self.assertEqual(rows["la-trappe-tripel"]["selected"], 1)
        self.assertEqual(rows["la-trappe-quadrupel"]["remaining"], 1)
        self.assertEqual(rows["jack-daniels-mini"]["remaining"], 0)
        self.assertEqual(Game(initial_state=game.s).s["drink_stock"], game.s["drink_stock"])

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
        self.assertEqual(c["wheel"]["players"][-1], self.a["id"])
        with patch("engine.random.choices", return_value=[0]):
            for _ in range(3):
                self.game.host_action("wheel_spin", payload)
                with self.assertRaises(ValueError):
                    self.game.host_action("wheel_next", payload)
                c["wheel"]["attempts"][-1]["reveal_at"] = now() - 1
                self.game.host_action("wheel_next", payload)
        self.assertTrue(c["wheel"]["done"])
        self.assertEqual(len(self.game.s["history"][-1]["results"]["wheel_attempts"]), 3)

    def test_fortune_odds_and_atomic_target_effects(self):
        self.assertEqual(sum(option[1] for option in FORTUNE_OPTIONS), 100)
        self.assertEqual(FORTUNE_OPTIONS[4][1], 0)
        for index, expected in ((6, (6, 0)), (7, (4, 0)), (0, (6, 2))):
            with self.subTest(index=index):
                game = Game(initial_state=self.game.s)
                game.start_round("perfect20")
                game.host_action("skip", {})
                c = game.s["current"]
                c["wheel"] = game._wheel([self.a["id"]], fortune_index=0, opened=True)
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
        c["wheel"] = game._wheel([p["id"] for p in (self.a, self.b, self.c)], opened=True)
        game = Game(initial_state=game.s)
        c = game.s["current"]
        self.assertEqual(c["wheel"]["options"], WHEEL_OPTIONS)
        self.assertEqual(c["wheel"]["options"], game.s["settings"]["wheel"])
        for slot, person, initial, remaining in ((1, self.a, 4, 1), (2, self.b, 3, 1), (1, self.c, 1, 0)):
            game.player(person["token"])["budget"] = initial
            payload = {"round_id": c["id"]}
            with patch("engine.random.choices", return_value=[slot]):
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

    def test_minigame_wheels_wait_for_host_and_play_doom_before_fortune(self):
        game = self.game
        game.start_round("perfect20")
        game.advance()
        game.advance()
        c = game.s["current"]
        c["started_at"] = now() - 21
        for person, seconds in zip((self.a, self.b, self.c), (20, 21, 22)):
            game.submit(person["token"], c["id"], seconds)
        wheel = c["wheel"]
        c["reveal_at"] = now() - 600
        game.tick()
        self.assertEqual(wheel["players"], [self.c["id"], self.b["id"], self.a["id"]])
        self.assertFalse(wheel["open"])
        self.assertFalse(wheel["attempts"])
        payload = {"round_id": c["id"]}
        game.host_action("wheel_open", payload)
        for slot, person in enumerate((self.c, self.b, self.a)):
            entries = game._wheel_entries(wheel)
            self.assertEqual(entries[0][0], FORTUNE_OPTIONS[0][0] if slot == 2 else WHEEL_OPTIONS[0])
            game.tick()
            self.assertEqual(len(wheel["attempts"]), slot)
            with patch("engine.random.choices", return_value=[0]):
                game.host_action("wheel_spin", {**payload, "slot": slot})
            attempt = wheel["attempts"][-1]
            self.assertEqual((attempt["slot"], attempt["player"]), (slot, person["id"]))
            attempt["reveal_at"] = now() - 60
            game.tick()
            game.tick()
            self.assertEqual(wheel["index"], slot)
            game.host_action("wheel_next", {**payload, "slot": slot, "attempt_id": attempt["id"]})
            if not wheel["done"]:
                with self.assertRaises(ValueError):
                    game.host_action("wheel_spin", {**payload, "slot": slot})
        self.assertTrue(wheel["done"])
        self.assertFalse(wheel["open"])

    def test_legacy_automatic_wheel_waits_for_host_after_reload(self):
        game = self.game
        game.start_round("perfect20")
        game.host_action("skip", {})
        c = game.s["current"]
        game.s["schema_version"] = 16
        c["wheel"] = game._wheel([self.a["id"], self.c["id"], self.b["id"]])
        c["wheel"].update(fortune_first=True, automatic=True, auto_at=now()-60)
        restored = Game(initial_state=game.s)
        restored.tick()
        wheel = restored.s["current"]["wheel"]
        self.assertEqual(wheel["players"], [self.c["id"], self.b["id"], self.a["id"]])
        self.assertEqual(wheel["fortune_index"], 2)
        self.assertFalse(wheel["open"])
        self.assertFalse(wheel["attempts"])

    def test_singalong_pass_opens_awards(self):
        c = self._singalong_result()
        self.game.host_action("singalong_result", {"round_id": c["id"], "verdict": "pass"})
        self.assertEqual(self.game.s["awards_stage"], 0)
        self.assertIsNone(c.get("wheel"))

    def _singalong_result(self):
        self.game.s["counts"]["auction"] = 4
        self.game.s["cursor"] = len(self.game.s["schedule"]) - 1
        self.game.start_round("auction")
        self.game.advance()
        self.game.advance()
        c = self.game.s["current"]
        for p, bid in zip((self.a, self.b, self.c), (0, 1, 2)):
            self.game.submit(p["token"], c["id"], bid)
        return c

    def test_singalong_failure_opens_doom_without_penalty(self):
        c = self._singalong_result()
        payload = {"round_id": c["id"]}
        self.game.host_action("singalong_result", {**payload, "verdict": "fail"})
        self.assertEqual(self.game.player(self.a["token"])["budget"], 4)
        self.assertTrue(c["wheel"]["open"])
        self.assertEqual(c["wheel"]["players"], [self.a["id"]])
        self.assertIsNone(c["wheel"]["fortune_index"])
        self.assertEqual(self.game.s["awards_stage"], -1)
        self.assertTrue(any("René Le Blanc" in award["title"] for award in self.game.awards()))
        with self.assertRaises(ValueError):
            self.game.host_action("singalong_result", {**payload, "verdict": "fail"})
        self.game.tick()
        self.assertFalse(c["wheel"]["attempts"])
        with patch("engine.random.choices", return_value=[0]):
            self.game.host_action("wheel_spin", payload)
        attempt = c["wheel"]["attempts"][-1]
        attempt["reveal_at"] = now() - 8
        self.game.tick()
        self.assertFalse(c["wheel"]["done"])
        self.game.host_action("wheel_next", {**payload, "attempt_id": attempt["id"]})
        self.assertTrue(c["wheel"]["done"])
        self.assertEqual(self.game.s["awards_stage"], 0)
