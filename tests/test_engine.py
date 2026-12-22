import tempfile
import unittest
from pathlib import Path

from engine import Game, default_state, haversine, normalized_rebus, now, position_points, settle_auction, timed_positions

class RulesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.game = Game(Path(self.tmp.name) / "game.sqlite3")
        self.p1 = self.game.join(self.game.s["room"], "Aap Een")
        self.p2 = self.game.join(self.game.s["room"], "Aap Twee")
        self.assertEqual(self.p1["budget"], 4)
        # Give the legacy budget and replay tests a larger fixture balance.
        self.game.s["settings"]["budget"] = 20
        self.p1["budget"] = self.p2["budget"] = 20

    def tearDown(self):
        self.tmp.cleanup()

    def active(self, kind):
        self.game.start_round(kind)
        for _ in range(3):
            if self.game.s["current"]["phase"] == "active":
                break
            self.game.advance()
        return self.game.s["current"]

    def test_budget_and_no_double_submission(self):
        c = self.active("auction")
        with self.assertRaises(ValueError):
            self.game.submit(self.p1["token"], c["id"], 21)
        self.game.submit(self.p1["token"], c["id"], 10)
        with self.assertRaises(ValueError):
            self.game.submit(self.p1["token"], c["id"], 11)
        self.game.submit(self.p2["token"], c["id"], 5)
        ps = self.game.s["players"]
        self.assertEqual(ps[0]["budget"], 10)
        self.assertEqual(ps[1]["budget"], 20)
        self.assertEqual([p["stats"]["bid_total"] for p in ps], [10, 5])
        self.assertEqual([p["stats"]["spent"] for p in ps], [10, 0])
        self.assertEqual(ps[1]["stats"]["auctions"], 1)

    def test_ephemeral_state_mode_for_serverless_requests(self):
        state = self.game.s
        game = Game(initial_state=state)
        game.join(game.s["room"], "Aap Drie")
        self.assertEqual(len(game.s["players"]), 3)
        self.assertEqual(len(state["players"]), 2)
        restored = Game(initial_state=game.s)
        self.assertEqual(restored.s["room"], game.s["room"])
        self.assertEqual(restored.s["revision"], game.s["revision"])

    def test_equal_lowest_bids_start_reaction_duel(self):
        third = self.game.join(self.game.s["room"], "Aap Drie")
        c = self.active("auction")
        self.game.submit(self.p1["token"], c["id"], 0)
        self.game.submit(self.p2["token"], c["id"], 0)
        self.game.submit(third["token"], c["id"], 20)
        self.assertEqual(c["phase"], "tie_reveal")
        self.assertEqual(set(c["tie_ids"]), {self.p1["id"], self.p2["id"]})
        self.assertEqual(self.game.s["players"][2]["budget"], 20)
        self.game.advance()
        self.assertEqual(c["phase"], "tie_prepare")
        c["prepare_until"] = now() - 1
        self.game.host_action("start_duel", {})
        self.assertEqual(c["phase"], "tie_duel")
        c["go_at"] = now() - 0.1
        c["ends_at"] = now() + 6
        self.game.submit(self.p1["token"], c["id"], 220)
        self.game.submit(self.p2["token"], c["id"], 410)
        self.assertEqual(c["phase"], "results")
        self.assertEqual(c["results"]["loser"], self.p2["id"])
        self.assertEqual(c["results"]["duel"], {self.p1["id"]: 220, self.p2["id"]: 410})
        self.assertEqual(set(c["results"]["duel_ids"]), set(c["tie_ids"]))
        self.assertEqual(sum(p["stats"]["auctions"] for p in self.game.s["players"]), 1)
        self.assertEqual(self.game.s["players"][2]["budget"], 0)

    def test_all_zero_bids_require_duel_and_missing_tap_loses(self):
        c = self.active("auction")
        self.game.submit(self.p1["token"], c["id"], 0)
        self.game.submit(self.p2["token"], c["id"], 0)
        self.assertEqual(c["phase"], "tie_reveal")
        self.game.advance()
        c["prepare_until"] = now() - 1
        self.game.host_action("start_duel", {})
        c["go_at"] = now() - 0.1
        c["ends_at"] = now() + 6
        self.game.submit(self.p1["token"], c["id"], 300)
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["results"]["loser"], self.p2["id"])
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [20, 20])

    def test_christmas_session_keeps_content_and_removes_test_results(self):
        catalog = self.game.s["catalog"]
        settings = self.game.s["settings"]
        old_room = self.game.s["room"]
        old_token = self.p1["token"]
        old_session = self.game.s["session_id"]
        settings["budget"] = 65  # an old live session must still restart at the current four-sip rule
        self.active("auction")
        self.game.host_action("start_christmas", {})
        self.assertEqual(self.game.s["mode"], "live")
        self.assertEqual(self.game.s["players"], [])
        self.assertEqual(self.game.s["history"], [])
        self.assertIsNone(self.game.s["current"])
        self.assertEqual(self.game.s["catalog"], catalog)
        self.assertEqual(self.game.s["settings"], settings)
        self.assertEqual(len(self.game.s["schedule"]), 13)
        self.assertEqual(self.game.s["settings"]["budget"], 4)
        self.assertEqual(self.game.s["cursor"], 0)
        self.assertTrue(all(count == 0 for count in self.game.s["counts"].values()))
        self.assertNotEqual(self.game.s["room"], old_room)
        self.assertNotEqual(self.game.s["session_id"], old_session)
        self.assertIsNone(self.game.player(old_token))
        with self.assertRaises(ValueError):
            self.game.join(old_room, "Aap Een", token=old_token)
        with self.assertRaises(ValueError):
            self.game.host_action("seed_bots", {})
        first = self.game.join(self.game.s["room"], "Aap Een", token=old_token)
        second = self.game.join(self.game.s["room"], "Aap Twee")
        self.assertNotEqual(first["token"], old_token)
        self.assertEqual([first["budget"], second["budget"]], [4, 4])
        self.game.start_round()
        self.assertEqual((self.game.s["current"]["kind"], self.game.s["current"]["number"], self.game.s["current"]["auction_number"]), ("perfect20", 1, None))

    def test_old_bonus_points_do_not_add_a_second_currency(self):
        self.game.s["catalog"]["perfect20"][0]["bonus_points_first"] = 5
        c = self.active("perfect20")
        c["started_at"] = now() - 21
        self.game.submit(self.p1["token"], c["id"], 20)
        self.game.submit(self.p2["token"], c["id"], 25)
        self.assertEqual(self.game.s["players"][0]["score"], 8)
        self.assertNotIn("bonus_points", c["results"])

    def test_minigame_sips_are_awarded_once_and_survive_reconnect(self):
        third = self.game.join(self.game.s["room"], "Aap Drie")
        c = self.active("perfect20")
        c["started_at"] = now() - 21
        for person, seconds in ((self.p1, 20), (self.p2, 22), (third, 25)):
            self.game.submit(person["token"], c["id"], seconds)
        self.assertEqual(c["results"]["sips"], {self.p1["id"]: 8, self.p2["id"]: 6, third["id"]: 5})
        self.assertTrue(all("points" not in rank for rank in c["results"]["ranks"].values()))
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [28, 26, 25])
        self.assertEqual([p["score"] for p in self.game.s["players"]], [8, 6, 5])
        restored = Game(self.game.db)
        self.assertEqual([p["budget"] for p in restored.s["players"]], [28, 26, 25])
        restored.public_state(self.p1["token"])
        self.assertEqual([p["budget"] for p in restored.s["players"]], [28, 26, 25])
        restored.host_action("replay", {})
        self.assertEqual([p["budget"] for p in restored.s["players"]], [20, 20, 20])

    def test_correcting_earned_sips_updates_available_budget(self):
        self.game.host_action("correct_score", {"id": self.p1["id"], "score": 4})
        player = self.game.s["players"][0]
        self.assertEqual((player["score"], player["stats"]["sips_earned"], player["budget"]), (4, 4, 24))
        player["budget"] = 2
        with self.assertRaisesRegex(ValueError, "negatief"):
            self.game.host_action("correct_score", {"id": self.p1["id"], "score": 0})

    def test_ten_player_sip_distribution(self):
        people = [self.p1, self.p2] + [self.game.join(self.game.s["room"], f"Aap {i}") for i in range(3, 11)]
        c = self.active("perfect20")
        c["started_at"] = now() - 22
        for index, person in enumerate(people):
            self.game.submit(person["token"], c["id"], 20 + index * .1)
        self.assertEqual([c["results"]["sips"][person["id"]] for person in people], [8, 6, 5, 4, 3, 2, 1, 1, 0, 0])
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [28, 26, 25, 24, 23, 22, 21, 21, 20, 20])

    def test_new_start_budget_preserves_existing_balances_and_rewards(self):
        old = self.game.s
        old["schema_version"] = 14
        old["settings"]["budget"] = 3
        old["players"][0]["budget"] = -2
        old["players"][0]["score"] = 7
        old["history"] = [{"kind": "perfect20", "results": {"sips": {self.p1["id"]: 7}}}]
        game = Game(initial_state=old)
        self.assertEqual(game.s["players"], old["players"])
        self.assertEqual(game.s["history"], old["history"])
        self.assertEqual(game.s["session_id"], old["session_id"])
        self.assertEqual(game.join(game.s["room"], "Nieuwe Aap")["budget"], 4)

    def test_existing_session_migrates_without_resetting_players_or_results(self):
        old = default_state()
        old["schema_version"] = 3
        old["settings"]["budget"] = 65
        old["schedule"] = ["auction", "perfect20", "auction", "rebus"]
        old["cursor"] = 1
        old["players"] = self.game.s["players"]
        old["players"][0]["budget"] = 11
        old["players"][0]["score"] = 5
        old["history"] = [{"kind": "auction", "results": {"bids": {}}}, {"kind": "rebus", "results": {"ranks": {}}}]
        migrated = Game(initial_state=old).s
        self.assertEqual(migrated["settings"]["budget"], 20)
        self.assertEqual(migrated["players"][0]["budget"], 11)
        self.assertEqual(migrated["players"][0]["score"], migrated["players"][0]["stats"]["sips_earned"])
        self.assertEqual(migrated["history"], old["history"])
        self.assertEqual(migrated["schedule"][0], "auction")
        self.assertEqual(migrated["schedule"][1], "perfect20")
        self.assertNotIn("rebus", migrated["schedule"][migrated["cursor"]:])

    def test_old_competition_score_becomes_earned_sips_without_changing_budget(self):
        state = default_state()
        state["schema_version"] = 5
        player = self.game.s["players"][0].copy()
        player["budget"] = 37
        player["score"] = 42
        player["stats"] = {**player["stats"], "sips_earned": 12}
        state["players"] = [player]
        restored = Game(initial_state=state)
        self.assertEqual(restored.s["players"][0]["score"], 12)
        self.assertEqual(restored.s["players"][0]["budget"], 37)

    def test_auction_alternatives_disappear_without_resetting_session(self):
        state = default_state()
        state["schema_version"] = 6
        state["catalog"]["auction"][0]["alternative"] = "Oude tekst"
        state["current"] = {"kind": "auction", "content": {"text": "Opdracht", "alternative": "Oude tekst"}}
        state["history"] = [{"kind": "auction", "content": {"alternative": "Oude tekst"}, "results": {}}]
        state["players"] = self.game.s["players"]
        migrated = Game(initial_state=state).s
        self.assertEqual(migrated["schema_version"], 7)
        self.assertEqual(len(migrated["players"]), 2)
        self.assertNotIn("alternative", migrated["catalog"]["auction"][0])
        self.assertNotIn("alternative", migrated["current"]["content"])
        self.assertNotIn("alternative", migrated["history"][0]["content"])

    def test_import_cannot_restore_auction_alternative(self):
        self.game.host_action("import", {"data": {"catalog": {"auction": [{"title": "Test", "text": "Doe de opdracht.", "alternative": "Oude tekst"}]}}})
        self.assertNotIn("alternative", self.game.s["catalog"]["auction"][0])

    def test_auction_assignment_can_only_be_marked_done(self):
        c = self.active("auction")
        self.game.submit(self.p1["token"], c["id"], 10)
        self.game.submit(self.p2["token"], c["id"], 5)
        budgets = [p["budget"] for p in self.game.s["players"]]
        for choice in ("skip", "alternative"):
            with self.assertRaises(ValueError):
                self.game.host_action("auction_choice", {"choice": choice})
            with self.assertRaises(ValueError):
                self.game.submit(self.p2["token"], c["id"], choice)
        self.game.submit(self.p2["token"], c["id"], "accept")
        self.assertEqual(self.game.s["history"][-1]["results"]["choice"], "accept")
        self.assertEqual([p["budget"] for p in self.game.s["players"]], budgets)

    def test_host_can_correct_auction_assignment_and_task(self):
        c = self.active("auction")
        self.game.submit(self.p1["token"], c["id"], 10)
        self.game.submit(self.p2["token"], c["id"], 5)
        self.game.host_action("assignment", {"id": self.p1["id"]})
        self.game.host_action("change_task", {"text": "Nieuwe testopdracht", "alternative": "Zonder drankje"})
        self.assertEqual([p["budget"] for p in self.game.s["players"]], [20, 15])
        self.assertEqual(c["results"]["loser"], self.p1["id"])
        self.assertEqual(c["content"]["text"], "Nieuwe testopdracht")
        self.assertNotIn("alternative", c["content"])

    def test_secret_answers_and_reconnect(self):
        c = self.active("closest")
        self.assertNotIn("answer", self.game.public_state(self.p1["token"])["current"]["content"])
        self.assertEqual(self.game.join(self.game.s["room"], "Wrong", self.p1["token"])["id"], self.p1["id"])
        self.assertEqual(len(self.game.s["players"]), 2)
        reloaded = Game(Path(self.tmp.name) / "game.sqlite3")
        self.assertEqual(reloaded.player(self.p1["token"])["id"], self.p1["id"])

    def test_perfect_20_precision_and_scoring(self):
        c = self.active("perfect20")
        c["started_at"] = now() - 21
        self.game.submit(self.p1["token"], c["id"], 20.013)
        self.game.submit(self.p2["token"], c["id"], 21.247)
        self.assertAlmostEqual(c["results"]["detail"][self.p1["id"]]["deviation"], .013)
        self.assertEqual(self.game.s["players"][0]["score"], 8)
        self.assertEqual(self.game.s["players"][1]["score"], 6)

    def test_shared_rank_points(self):
        ranks = position_points({"a": 4, "b": 4, "c": 2}, [10, 7, 5, 3, 1, 0])
        self.assertEqual(ranks["a"], {"rank": 1, "points": 8.5})
        self.assertEqual(ranks["b"], {"rank": 1, "points": 8.5})
        self.assertEqual(ranks["c"]["points"], 0)

    def test_equal_minigame_score_uses_millisecond_speed(self):
        ranks = timed_positions({"a": 4, "b": 4, "c": 2}, {"a": 1200.5, "b": 1200.4, "c": 100})
        self.assertEqual([ranks[pid]["rank"] for pid in ("a", "b", "c")], [2, 1, 3])
        c = self.active("memory")
        c["started_at"] = now() - 121
        self.game.submit(self.p1["token"], c["id"], ["Lowlands"], elapsed_ms=24000.5)
        self.game.submit(self.p2["token"], c["id"], ["Lowlands"], elapsed_ms=24000.4)
        self.assertEqual(c["results"]["ranks"][self.p2["id"]]["rank"], 1)
        self.assertEqual(c["results"]["sips"][self.p2["id"]], 8)

    def test_five_auctions_and_special_highest_bidder(self):
        self.assertEqual(len(self.game.s["catalog"]["auction"]), 5)
        self.assertEqual(len({item["title"] for item in self.game.s["catalog"]["auction"]}), 4)
        self.assertEqual([i+1 for i,item in enumerate(self.game.s["catalog"]["auction"]) if item.get("decider_rule")], [4])
        third = self.game.join(self.game.s["room"], "Aap Drie")
        self.game.s["counts"]["auction"] = 3
        c = self.active("auction")
        self.game.submit(self.p1["token"], c["id"], 1)
        self.game.submit(self.p2["token"], c["id"], 8)
        self.game.submit(third["token"], c["id"], 8)
        self.assertIsNone(c["results"]["decider"])
        self.assertEqual(set(c["results"]["highest_ids"]), {self.p2["id"], third["id"]})
        self.assertEqual(c["results"]["loser"], self.p1["id"])

    def test_replay_restores_scores(self):
        c = self.active("perfect20")
        c["started_at"] = now() - 21
        self.game.submit(self.p1["token"], c["id"], 20)
        self.game.submit(self.p2["token"], c["id"], 23)
        self.assertEqual(self.game.s["players"][0]["score"], 8)
        self.game.host_action("replay", {})
        self.assertEqual(self.game.s["players"][0]["score"], 0)
        self.assertEqual(len(self.game.s["history"]), 0)

    def test_haversine(self):
        self.assertAlmostEqual(haversine(52.37317, 4.89066, 52.37317, 4.89066), 0)
        self.assertTrue(420 < haversine(52.37317, 4.89066, 48.85837, 2.29448) < 440)

    def test_settle_rejects_over_budget(self):
        with self.assertRaises(ValueError):
            settle_auction(self.game.s["players"], {self.p1["id"]: 100, self.p2["id"]: 0}, self.p2["id"])

    def test_all_eight_minigames_complete(self):
        answers = {
            "perfect20": (20.012, 21.3),
            "rebus": (" BRO net uit de bios #captain amarica #sival wat ", "bro net uit de bios #captain amarica #sival wat"),
            "reaction": ({"ms": 210, "false": False}, {"ms": 420, "false": False}),
            "memory": (["Lowlands", "LOWLANDS", "Mallorca"], ["Poker"]),
        }
        for kind, (a, b) in answers.items():
            with self.subTest(kind=kind):
                c = self.active(kind)
                if kind == "reaction":
                    c["go_at"] = 0
                    c["started_at"] = now() - 21
                    c["ends_at"] = now() + 4
                if kind == "perfect20":
                    c["started_at"] = now() - 21
                if kind == "memory":
                    c["started_at"] = now() - 121
                self.game.submit(self.p1["token"], c["id"], a)
                self.game.submit(self.p2["token"], c["id"], b)
                if kind == "rebus":
                    self.assertEqual(c["phase"], "reveal_pending")
                    self.game.advance()
                self.assertEqual(c["phase"], "results")
                self.assertIsNotNone(c["results"])
        c = self.active("higherlower")
        for step, item in enumerate(c["series_items"]):
            correct = "higher" if item["second"]["followers"] > item["first"]["followers"] else "lower"
            self.game.submit(self.p1["token"], c["id"], correct, step)
            self.game.submit(self.p2["token"], c["id"], "lower" if correct == "higher" else "higher", step)
            c["reveal_at"] = now() - 5
            self.game.tick()
        self.assertEqual(c["phase"], "results")
        self.assertEqual(len(c["results"]["rounds"]), c["series_total"])
        for kind in ("minority", "geo"):
            with self.subTest(kind=kind):
                c = self.active(kind)
                for step in range(c["series_total"]):
                    if step:
                        self.game.advance()
                        if kind == "geo":
                            self.game.advance()
                        self.assertEqual(c["phase"], "active")
                    if kind == "minority":
                        a, b = 0, 1
                    else:
                        a = {"lat": c["content"]["lat"], "lng": c["content"]["lng"]}
                        b = {"lat": 0, "lng": 0}
                    self.game.submit(self.p1["token"], c["id"], a, step)
                    self.game.submit(self.p2["token"], c["id"], b, step)
                    self.assertEqual(c["phase"], "subresults")
                self.game.advance()
                self.assertEqual(c["phase"], "results")
                self.assertEqual(len(c["results"]["rounds"]), c["series_total"])

    def test_rebus_aliases_and_retry(self):
        c = self.active("rebus")
        self.assertAlmostEqual(c["ends_at"] - c["started_at"], 300, delta=.01)
        canonical = "Bro net uit de bios #captain amarica #sival wat"
        for variant in (canonical, "bro net uit de bios captain amarica sival wat",
                        "Bro net uit de bios CaptainAmarica SivalWat",
                        "bronetuitdebioscaptainamaricasivalwat"):
            self.assertEqual(normalized_rebus(variant), normalized_rebus(canonical))
        for wrong in ("Bro net uit de bios Captain America Sival Wat",
                      "Bro net uit de bios Captain Amarica Civil War"):
            self.assertNotEqual(normalized_rebus(wrong), normalized_rebus(canonical))
        self.assertEqual(self.game.submit(self.p1["token"], c["id"], "fout"), {"correct": False})
        self.assertEqual(c["submissions"], {})
        self.game.submit(self.p1["token"], c["id"], "Bro net uit de bios CaptainAmarica SivalWat")
        self.assertIn(self.p1["id"], c["submissions"])
        self.assertNotIn("caption_image", self.game.public_state(self.p2["token"])["current"]["content"])

    def test_memory_catalog_updates_existing_session_and_keeps_final_word_last(self):
        old = self.game.s
        old["schema_version"] = 15
        old["catalog"]["memory"][0]["items"] = ["Scoop", "DOB", "Nigger", "Mallorca"]
        game = Game(initial_state=old)
        game.start_round("memory")
        shown = game.s["current"]["content"]["items"]
        self.assertEqual(shown[-1], "Roland Holst")
        self.assertEqual(set(shown), {
            "Mallorca", "Paskie", "club nl", "pontje", "Scoop", "Sanne Blind", "Floortje",
            "Vijzelgracht", "Anne Frank", "Tobacco", "DOB", "Vechtstede", "Roland Holst",
        })
        self.assertEqual(len(shown), len(set(shown)))

    def test_memory_duplicates_count_once(self):
        c = self.active("memory")
        self.assertAlmostEqual(c["ends_at"] - c["started_at"], 200, delta=.01)
        with self.assertRaisesRegex(ValueError, "Wacht"):
            self.game.submit(self.p1["token"], c["id"], ["Lowlands"])
        c["started_at"] = now() - 121
        self.game.submit(self.p1["token"], c["id"], ["Lowlands", "LOWLANDS", "Skate Cafe", "Meester Nik", "onzin"])
        self.game.submit(self.p2["token"], c["id"], ["Poker"])
        detail = c["results"]["detail"][self.p1["id"]]
        self.assertEqual(detail["count"], 3)
        self.assertEqual(detail["total"], 28)
        self.assertIn("Mallorca", detail["forgotten"])
        self.assertTrue(detail["responses"][1]["duplicate"])

    def test_geo_coordinates_hidden_before_reveal(self):
        self.active("geo")
        state = self.game.public_state(self.p1["token"])
        self.assertNotIn("lat", state["current"]["content"])
        self.assertNotIn("lng", state["current"]["content"])

    def test_reaction_false_start_loses(self):
        c = self.active("reaction")
        self.assertGreaterEqual(c["ends_at"] - c["started_at"], 25)
        self.assertGreaterEqual(c["ends_at"] - c["go_at"], 7)
        self.assertGreaterEqual(c["go_at"] - c["started_at"], 10)
        self.assertLessEqual(c["go_at"] - c["started_at"], 20)
        self.game.submit(self.p1["token"], c["id"], {"ms": 0, "false": True})
        c["go_at"] = now() - 2
        self.game.submit(self.p2["token"], c["id"], {"ms": 350, "false": False})
        self.assertEqual(c["phase"], "active")
        c["started_at"] = now() - 21
        c["ends_at"] = now() + 4
        c["go_at"] = now() - 4
        self.game.tick()
        self.assertEqual(c["results"]["ranks"][self.p2["id"]]["rank"], 1)

    def test_closest_starts_with_four_new_questions_and_hides_answers(self):
        c = self.active("closest")
        self.assertEqual(c["series_total"], 4)
        self.assertEqual([item["answer"] for item in c["series_items"]], [165, 2059976, 0, 60500])
        self.assertNotIn("answer", self.game.public_state(self.p1["token"])["current"]["content"])
        self.assertNotIn("series_items", self.game.public_state(self.p1["token"])["current"])

    def test_minority_equal_gives_no_points(self):
        c = self.active("minority")
        self.game.submit(self.p1["token"], c["id"], 0)
        self.game.submit(self.p2["token"], c["id"], 1)
        self.assertEqual([p["score"] for p in self.game.s["players"]], [0, 0])

    def test_imported_player_claims_existing_profile(self):
        self.game.host_action("import", {"data": {"players": [{"name": "Aap Drie", "photo": "/uploads/foto.png", "instagram": {"followers": 123}}]}})
        before = len(self.game.s["players"])
        claimed = self.game.join(self.game.s["room"], "Aap Drie")
        self.assertEqual(len(self.game.s["players"]), before)
        self.assertFalse(claimed["claimable"])
        self.assertEqual(claimed["instagram"]["followers"], 123)

if __name__ == "__main__":
    unittest.main()
