import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from data import CATALOG, schedule
from engine import Game, default_state, now
from series import GEO_TIMEOUT_KM, higherlower_sequence, memory_results


class SeriesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "game.sqlite3"
        self.game = Game(self.path)
        self.people = [self.game.join(self.game.s["room"], name) for name in ("Aap A", "Aap B", "Aap C")]

    def tearDown(self):
        self.tmp.cleanup()

    def begin(self, kind):
        self.game.start_round(kind)
        self.game.advance()
        self.game.advance()
        if kind == "geo":
            self.game.advance()
        return self.game.s["current"]

    def next_question(self):
        self.game.advance()  # next question starts immediately, except Geo video preview
        if self.game.s["current"]["kind"] == "geo":
            self.assertEqual(self.game.s["current"]["phase"], "preview")
            self.game.advance()  # host starts the map immediately after the video
        self.assertEqual(self.game.s["current"]["phase"], "active")

    def test_equal_series_scores_use_total_answer_time(self):
        for kind in ("closest", "minority", "geo"):
            with self.subTest(kind=kind):
                c = self.begin(kind)
                for step in range(c["series_total"]):
                    if step:
                        self.next_question()
                    if kind == "closest":
                        answers = [c["content"]["answer"]] * 3
                    elif kind == "minority":
                        answers = [0, 0, 1]
                    else:
                        answers = [{"lat": c["content"]["lat"], "lng": c["content"]["lng"]}] * 3
                    for person, answer, elapsed in zip(self.people, answers, (1000, 2000, 3000)):
                        self.game.submit(person["token"], c["id"], answer, step, elapsed_ms=elapsed)
                self.game.advance()
                ranks = c["results"]["ranks"]
                self.assertLess(ranks[self.people[0]["id"]]["rank"], ranks[self.people[1]["id"]]["rank"])
                self.assertEqual(len({entry["rank"] for entry in ranks.values()}), 3)

    def test_geo_preview_waits_for_host_before_timer_and_hides_media_on_phone(self):
        self.game.start_round("geo")
        c = self.game.s["current"]
        self.game.advance()
        self.assertEqual(c["phase"], "preview")
        self.assertIsNone(c["ends_at"])
        phone = self.game.public_state(self.people[0]["token"])["current"]
        tv = self.game.public_state()["current"]
        self.assertNotIn("video", phone["content"])
        self.assertNotIn("image", phone["content"])
        self.assertTrue(tv["content"].get("image") or tv["content"].get("video"))
        self.assertNotIn("lat", tv["content"])
        self.game.tick()
        self.assertEqual(c["phase"], "preview")
        self.game.advance()
        self.assertEqual(c["phase"], "countdown")
        self.game.advance()
        self.assertEqual(c["phase"], "active")
        self.assertGreater(c["ends_at"], c["started_at"])
        active_phone = self.game.public_state(self.people[0]["token"])["current"]
        self.assertNotIn("video", active_phone["content"])
        self.assertNotIn("image", active_phone["content"])

    def test_geo_local_file_mapping_stays_in_catalog_and_off_player_phone(self):
        item = dict(self.game.s["catalog"]["geo"][0])
        item.pop("image", None)
        item.pop("video", None)
        item["local_file"] = "vakantie/locatie-01.mp4"
        self.game.host_action("catalog", {"kind": "geo", "index": 0, "item": item})
        self.game.start_round("geo")
        self.game.advance()
        phone = self.game.public_state(self.people[0]["token"])["current"]
        host = self.game.public_state(self.game.s["host_token"])["current"]
        self.assertNotIn("local_file", phone["content"])
        self.assertEqual(host["content"]["local_file"], "vakantie/locatie-01.mp4")
        self.assertEqual(self.game.s["catalog"]["geo"][0]["location"], item["location"])

    def test_geo_default_catalog_has_only_unique_personal_videos_and_mallorca_last(self):
        items = self.game.s["catalog"]["geo"]
        self.assertEqual(len(items), 7)
        self.assertEqual(len({item["local_file"] for item in items}), 7)
        self.assertTrue(all(item.get("personal_id") for item in items))
        self.assertEqual(items[5]["title"], "Shotje met slagroom")
        self.assertEqual(items[5]["location"], "Pau de Pita, R. Cmte. Matoso 76, 8650-357 Sagres, Portugal")
        self.assertAlmostEqual(items[5]["lat"], 37.008419)
        self.assertAlmostEqual(items[5]["lng"], -8.9384279)
        self.assertEqual(items[5]["video"], "")
        self.assertEqual(items[5]["local_file"], "Videos geoguesser /shotje-met-slagroom.mp4")
        self.assertIn("Mallorca", items[-1]["location"])
        self.assertIn("F98CFD67", items[-1]["local_file"])
        self.assertFalse(items[-1]["needs_pin"])
        self.assertAlmostEqual(items[-1]["lat"], 39.7164023007644)
        self.assertAlmostEqual(items[-1]["lng"], 2.77821797556215)

    def test_running_geo_series_replaces_only_future_round_six(self):
        self.game.start_round("geo")
        state = json.loads(json.dumps(self.game.s))
        state["schema_version"] = 7
        old = {**state["catalog"]["geo"][5], "title": "Caption: Recap", "location": "Basisweg 63, Amsterdam (Lofi)",
               "lat": 52.39125462, "lng": 4.82422186, "video": "/uploads/old.mp4",
               "local_file": "Videos geoguesser /old.mov", "personal_id": "copy_88162C3B-9ACB-4870-90A1-ED25C6A6C4A5"}
        state["catalog"]["geo"][5] = old
        state["current"]["series_items"][5] = old.copy()
        before = json.loads(json.dumps(state["current"]["series_items"][:5] + state["current"]["series_items"][6:]))
        restored_game = Game(initial_state=state)
        restored = restored_game.s
        self.assertEqual(restored["schema_version"], 8)
        self.assertEqual(restored["current"]["series_items"][5]["location"], "Pau de Pita, R. Cmte. Matoso 76, 8650-357 Sagres, Portugal")
        self.assertEqual(restored["current"]["series_items"][5]["video"], "")
        self.assertEqual(restored["current"]["series_items"][:5] + restored["current"]["series_items"][6:], before)
        restored["current"]["step_index"] = 4
        restored["current"]["phase"] = "subresults"
        restored_game.advance()
        self.assertEqual(restored["current"]["step_index"], 5)
        self.assertEqual(restored["current"]["phase"], "preview")
        self.assertEqual(restored["current"]["content"]["location"], "Pau de Pita, R. Cmte. Matoso 76, 8650-357 Sagres, Portugal")
        self.assertNotIn("location", restored_game.public_state()["current"]["content"])

    def test_simple_host_next_runs_geo_video_guess_result_then_next_video(self):
        self.game.start_round("geo")
        c = self.game.s["current"]
        self.game.host_action("next", {})
        self.assertEqual(c["phase"], "preview")
        self.assertIsNone(c["ends_at"])
        self.game.host_action("advance", {})
        self.assertEqual(c["phase"], "countdown")
        self.game.advance()
        self.assertEqual(c["phase"], "active")
        first = self.people[0]
        self.game.submit(first["token"], c["id"], {"lat": c["content"]["lat"], "lng": c["content"]["lng"]}, 0)
        self.game.advance()
        self.assertEqual(c["phase"], "subresults")
        self.assertEqual(c["results"]["detail"][first["id"]]["km"], 0)
        self.game.host_action("next", {})
        self.assertEqual(c["phase"], "preview")
        self.assertEqual(c["step_index"], 1)
        self.game.host_action("advance", {})
        self.assertEqual(c["phase"], "active")
        self.assertEqual([p["score"] for p in self.game.s["players"]], [0, 0, 0])

    def test_simple_host_next_auto_starts_other_games(self):
        self.game.host_action("next", {})
        c = self.game.s["current"]
        self.assertEqual(c["kind"], "auction")
        self.assertEqual(c["phase"], "intro")
        self.assertTrue(c["auto_intro"])
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["phase"], "countdown")
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["phase"], "active")
        c["phase"] = "results"
        c["results"] = {"skipped": True}
        self.game.host_action("next", {})
        following = self.game.s["current"]
        self.assertEqual(following["kind"], "perfect20")
        self.assertEqual(following["phase"], "intro")
        self.assertTrue(following["auto_intro"])

    def test_geo_skips_unpinned_or_unconfirmed_personal_locations(self):
        original = self.game.s["catalog"]["geo"]
        pending = {"title": "Nog pinnen", "image": "", "video": "/bronmateriaal/locaties/concept.m4v",
                   "location": "Adres nog controleren", "lat": 0, "lng": 0, "needs_pin": True}
        uncertain = {**pending, "title": "Nog controleren", "needs_pin": False, "needs_match": True}
        ready = {**pending, "title": "Klaar", "lat": 52.4401351, "lng": 5.7674905,
                 "needs_pin": False, "needs_match": False}
        self.game.s["catalog"]["geo"] = [pending, uncertain, ready] + original
        self.game.start_round("geo")
        titles = [item["title"] for item in self.game.s["current"]["series_items"]]
        self.assertIn("Klaar", titles)
        self.assertNotIn("Nog pinnen", titles)
        self.assertNotIn("Nog controleren", titles)
        self.assertEqual(len(titles), self.game.s["settings"]["series_rounds"]["geo"])
        self.assertEqual(len({item["video"] for item in self.game.s["current"]["series_items"]}), len(titles))
        self.game.s["current"] = None
        pending["lat"], pending["lng"], pending["needs_pin"] = 39.7, 2.8, False
        uncertain["needs_match"] = False
        self.game.start_round("geo")
        next_titles = [item["title"] for item in self.game.s["current"]["series_items"]]
        self.assertIn("Nog pinnen", next_titles)
        self.assertIn("Nog controleren", next_titles)

    def test_perfect_20_hides_time_and_times_out_at_35(self):
        c = self.begin("perfect20")
        self.assertAlmostEqual(c["ends_at"] - c["started_at"], 35, delta=.01)
        c["started_at"] = now() - 34
        view = self.game.public_state(self.people[0]["token"])["current"]
        self.assertIsNone(view["submitted_count"])
        self.game.submit(self.people[0]["token"], c["id"], 20.141)
        private_view = self.game.public_state(self.people[0]["token"])["current"]
        self.assertEqual(private_view["submissions"][self.people[0]["id"]], True)
        self.assertNotIn("20.141", json.dumps(private_view))
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["phase"], "results")
        self.assertTrue(c["results"]["detail"][self.people[1]["id"]]["timeout"])
        self.assertAlmostEqual(c["results"]["detail"][self.people[0]["id"]]["deviation"], .141)

    def test_rebus_keeps_wrong_attempts_secret_until_result(self):
        self.game.start_round("rebus")
        intro = self.game.public_state(self.people[0]["token"])["current"]
        self.assertNotIn("image", intro["content"])
        self.assertNotIn("caption_image", json.dumps(intro))
        self.game.advance()
        countdown = self.game.public_state(self.people[0]["token"])["current"]
        self.assertNotIn("image", countdown["content"])
        self.game.advance()
        c = self.game.s["current"]
        with self.assertRaises(ValueError):
            self.game.advance()
        self.game.submit(self.people[0]["token"], c["id"], "apenfeest")
        self.game.submit(self.people[0]["token"], c["id"], "Bro net uit de bios #captain amarica #sival wat")
        other_view = self.game.public_state(self.people[1]["token"])["current"]
        self.assertEqual(other_view["attempts"], {self.people[1]["id"]: []})
        self.assertNotIn("caption_image", json.dumps(other_view))
        self.game.submit(self.people[1]["token"], c["id"], "BRO NET UIT DE BIOS #CAPTAIN AMARICA #SIVAL WAT")
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["phase"], "reveal_pending")
        pending = self.game.public_state(self.people[0]["token"])["current"]
        self.assertNotIn("caption_image", json.dumps(pending))
        self.assertNotIn("answers", json.dumps(pending))
        self.game.advance()
        attempts = c["results"]["detail"][self.people[0]["id"]]["attempts"]
        self.assertEqual([a["correct"] for a in attempts], [False, True])
        self.assertEqual([a["value"] for a in attempts], ["apenfeest", "Bro net uit de bios #captain amarica #sival wat"])
        self.assertIn("caption_image", c["content"])

    def test_rebus_five_minute_timeout_keeps_unsolved_players_last(self):
        c = self.begin("rebus")
        self.assertAlmostEqual(c["ends_at"] - c["started_at"], 300, delta=.01)
        self.game.submit(self.people[0]["token"], c["id"], "bronetuitdebioscaptainamaricasivalwat")
        self.game.submit(self.people[1]["token"], c["id"], "verkeerde spelling")
        c["ends_at"] = now() - 1
        self.game.tick()
        self.assertEqual(c["phase"], "reveal_pending")
        self.game.advance()
        self.assertEqual(c["phase"], "results")
        self.assertEqual(c["results"]["ranks"][self.people[0]["id"]]["rank"], 1)
        self.assertGreater(c["results"]["ranks"][self.people[1]["id"]]["rank"], 1)
        self.assertIsNone(c["results"]["detail"][self.people[1]["id"]]["seconds"])

    def test_host_can_finish_rebus_early_and_reveal_only_after_click(self):
        c = self.begin("rebus")
        self.game.submit(self.people[0]["token"], c["id"], "verkeerd antwoord")
        self.game.submit(self.people[0]["token"], c["id"], "bronetuitdebioscaptainamaricasivalwat")
        before = self.game.public_state(self.people[1]["token"])["current"]
        self.assertNotIn("caption_image", json.dumps(before))
        self.game.host_action("finish_round", {})
        self.assertEqual(c["phase"], "results")
        self.assertEqual(len(c["results"]["detail"][self.people[0]["id"]]["attempts"]), 2)
        self.assertIn("caption_image", c["content"])
        scores = [p["score"] for p in self.game.s["players"]]
        with self.assertRaises(ValueError):
            self.game.host_action("finish_round", {})
        self.assertEqual([p["score"] for p in self.game.s["players"]], scores)

    def test_host_can_finish_instagram_early_without_double_scoring(self):
        c = self.begin("higherlower")
        first = c["series_items"][0]
        correct = "higher" if first["second"]["followers"] > first["first"]["followers"] else "lower"
        self.game.submit(self.people[0]["token"], c["id"], correct, 0)
        self.game.host_action("finish_round", {})
        self.assertEqual(c["phase"], "results")
        self.assertEqual(len(c["results"]["rounds"]), c["series_total"])
        self.assertEqual(c["results"]["detail"][self.people[0]["id"]]["correct"], 1)
        self.assertEqual(c["results"]["detail"][self.people[1]["id"]]["correct"], 0)
        scores = [p["score"] for p in self.game.s["players"]]
        with self.assertRaises(ValueError):
            self.game.host_action("finish_round", {})
        self.assertEqual([p["score"] for p in self.game.s["players"]], scores)

    def test_host_can_finish_paused_question_but_not_countdown(self):
        self.game.start_round("closest")
        self.game.advance()
        self.game.host_action("pause", {})
        with self.assertRaises(ValueError):
            self.game.host_action("finish_round", {})
        self.game.host_action("resume", {})
        self.game.advance()
        self.game.host_action("pause", {})
        self.game.host_action("finish_round", {})
        self.assertEqual(self.game.s["current"]["phase"], "subresults")

    def test_closest_four_questions_count_as_one_game(self):
        c = self.begin("closest")
        self.assertEqual(c["series_total"], 4)
        starting_budgets = [p["budget"] for p in self.game.s["players"]]
        for index in range(4):
            answer = c["content"]["answer"]
            self.assertNotIn("answer", self.game.public_state(self.people[0]["token"])["current"]["content"])
            for person, guess in zip(self.people, (answer, answer + 1, answer + 100)):
                self.game.submit(person["token"], c["id"], guess, index)
            self.assertEqual(c["phase"], "subresults")
            self.assertEqual([p["budget"] for p in self.game.s["players"]], starting_budgets)
            self.assertEqual(c["results"]["detail"][self.people[0]["id"]]["deviation"], 0)
            self.assertEqual(c["results"]["standings"][self.people[0]["id"]], (index + 1) * 10)
            self.assertEqual([p["score"] for p in self.game.s["players"]], [0, 0, 0])
            if index < 3:
                self.game.host_action("next", {})
                self.assertEqual(c["phase"], "active")
                self.assertEqual(c["step_index"], index + 1)
        self.game.advance()
        self.assertEqual(c["phase"], "results")
        self.assertEqual(len(c["results"]["sips"]), len(self.people))
        self.assertTrue(all("points" not in rank for rank in c["results"]["ranks"].values()))
        self.assertEqual([p["budget"] for p in self.game.s["players"]],
                         [starting_budgets[i] + c["results"]["sips"][p["id"]] for i, p in enumerate(self.game.s["players"])])
        self.assertEqual(len(c["results"]["rounds"]), 4)
        self.assertEqual([p["score"] for p in self.game.s["players"]], [7, 6, 5])
        self.assertEqual(len(self.game.s["history"]), 1)

    def test_memory_accepts_one_typo_and_deduplicates(self):
        result = memory_results(["denneboom", "dennenboom", "kaars", "onzin"],
                                {"items": ["dennenboom", "kaars", "ster"]})
        self.assertEqual(result["count"], 2)
        self.assertTrue(result["responses"][0]["correct"])
        self.assertTrue(result["responses"][1]["duplicate"])
        self.assertFalse(result["responses"][3]["correct"])

    def test_higher_lower_order_and_one_award(self):
        sequence = higherlower_sequence(CATALOG["higherlower"])
        gaps = [item["difficulty_gap"] for item in sequence]
        self.assertEqual(len(sequence), 10)
        self.assertEqual([item["first"]["username"] for item in sequence[:1]] +
                         [item["second"]["username"] for item in sequence],
                         ["semknopjes_", "maartenoh", "reyer.vb", "willemnicolaas_", "ties.keijzer",
                          "rijkharmsen", "larskeijzerr", "bramsijbesma_", "goos.vm", "david._11", "sierd.vw"])
        self.assertEqual(gaps, [1061, 207, 26, 124, 59, 5, 3, 222, 8, 78])
        directions=["higher" if item["second"]["followers"] > item["first"]["followers"] else "lower" for item in sequence]
        self.assertEqual((directions.count("higher"), directions.count("lower")), (5, 5))
        self.assertFalse(any(directions[i] == directions[i+1] == directions[i+2] for i in range(len(directions)-2)))
        c = self.begin("higherlower")
        starting_scores = [p["score"] for p in self.game.s["players"]]
        for step in range(c["series_total"]):
            actual = "higher" if c["series_items"][step]["second"]["followers"] > c["series_items"][step]["first"]["followers"] else "lower"
            wrong = "lower" if actual == "higher" else "higher"
            for index, person in enumerate(self.people):
                choice = actual if index == 0 and step != 2 else wrong
                self.game.submit(person["token"], c["id"], choice, step)
            self.assertEqual([p["score"] for p in self.game.s["players"]], starting_scores)
            for progress in c["individual"].values():
                progress["reveal_until"] = 0
            self.game.tick()
            if step == 2:
                self.assertEqual(c["aggregate"][self.people[0]["id"]]["streak"], 0)
            if step == 3:
                self.assertEqual(c["aggregate"][self.people[0]["id"]]["streak"], 1)
        self.assertEqual(c["phase"], "results")
        self.assertEqual(len(self.game.s["history"]), 1)
        self.assertEqual(c["results"]["detail"][self.people[0]["id"]]["wrong"], 1)
        self.assertEqual(self.game.s["players"][0]["score"], 7)
        self.assertEqual(self.game.s["players"][0]["stats"]["positions"], [1])

    def test_equal_instagram_streak_is_decided_by_fastest_streak(self):
        c = self.begin("higherlower")
        for step, item in enumerate(c["series_items"]):
            correct = "higher" if item["second"]["followers"] > item["first"]["followers"] else "lower"
            for index, person in enumerate(self.people):
                self.game.submit(person["token"], c["id"], correct, step, elapsed_ms=1200 + index * 100)
            for progress in c["individual"].values():
                progress["reveal_until"] = 0
            self.game.tick()
        self.assertEqual([c["results"]["ranks"][p["id"]]["rank"] for p in self.people], [1, 2, 3])
        self.assertEqual([c["results"]["sips"][p["id"]] for p in self.people], [7, 6, 5])
        self.assertLess(c["results"]["tie_times_ms"][self.people[0]["id"]], c["results"]["tie_times_ms"][self.people[1]["id"]])

    def test_higher_lower_total_correct_beats_longer_streak(self):
        c = self.begin("higherlower")
        for step in range(c["series_total"]):
            actual = "higher" if c["series_items"][step]["second"]["followers"] > c["series_items"][step]["first"]["followers"] else "lower"
            wrong = "lower" if actual == "higher" else "higher"
            # A heeft zes goed, maar nooit een streak boven twee. B heeft vijf goed op rij.
            for person, good in zip(self.people, (step in (0, 1, 3, 4, 6, 8), step < 5, False)):
                self.game.submit(person["token"], c["id"], actual if good else wrong, step)
            for progress in c["individual"].values():
                progress["reveal_until"] = 0
            self.game.tick()
        a, b = self.people[:2]
        self.assertEqual(c["results"]["detail"][a["id"]]["correct"], 6)
        self.assertEqual(c["results"]["detail"][b["id"]]["best_streak"], 5)
        self.assertEqual(c["results"]["ranks"][a["id"]]["rank"], 1)
        self.assertEqual(c["results"]["ranks"][b["id"]]["rank"], 2)
        self.assertEqual(len(self.game.s["history"]), 1)

    def test_higher_lower_reports_good_or_wrong_only_to_submitter(self):
        c = self.begin("higherlower")
        actual = "higher" if c["content"]["second"]["followers"] > c["content"]["first"]["followers"] else "lower"
        wrong = "lower" if actual == "higher" else "higher"
        good_result = self.game.submit(self.people[0]["token"], c["id"], actual, 0)
        wrong_result = self.game.submit(self.people[1]["token"], c["id"], wrong, 0)
        self.assertEqual(good_result, {"correct": True})
        self.assertEqual(wrong_result, {"correct": False})
        self.assertTrue(self.game.public_state(self.people[0]["token"])["current"]["my_feedback"]["correct"])
        self.assertFalse(self.game.public_state(self.people[1]["token"])["current"]["my_feedback"]["correct"])
        other_view = self.game.public_state(self.people[2]["token"])["current"]
        self.assertEqual(other_view["submissions"], {})
        self.assertNotIn("my_feedback", other_view)
        self.assertNotIn("followers", other_view["content"]["second"])

    def test_higher_lower_players_advance_independently_and_timeout_counts_wrong(self):
        c = self.begin("higherlower")
        first = c["series_items"][0]
        correct = "higher" if first["second"]["followers"] > first["first"]["followers"] else "lower"
        a, b = self.people[:2]
        self.game.submit(a["token"], c["id"], correct, 0)
        c["individual"][a["id"]]["reveal_until"] = 0
        c["individual"][b["id"]]["started_at"] = now() - 11
        self.game.tick()
        self.assertEqual(c["individual"][a["id"]]["step"], 1)
        self.assertEqual(c["individual"][b["id"]]["step"], 0)
        self.assertEqual(c["aggregate"][b["id"]]["wrong"], 1)
        self.assertEqual(self.game.public_state(a["token"])["current"]["step_index"], 1)
        self.assertEqual(self.game.public_state(b["token"])["current"]["step_index"], 0)
        self.assertNotIn("followers", self.game.public_state(a["token"])["current"]["content"]["second"])

    def test_series_reward_settings_apply_to_every_step(self):
        self.game.s["catalog"]["geo"][0]["reward_first"] = "Tien virtuele punten"
        c = self.begin("geo")
        self.assertTrue(all(item.get("reward_first") == "Tien virtuele punten" for item in c["series_items"]))

    def test_minority_six_questions_count_once(self):
        self.assertEqual([tuple(item["options"]) for item in CATALOG["minority"]], [
            ("XTC", "MDMA"), ("Mims", "Fleur"), ("Shaffy", "Pinko"),
            ("Rob van Nood", "Adne"), ("Prr Prr Patapim", "Tum Tum Tum Sahur"),
            ("Feyenoord", "Ajax")])
        for item in CATALOG["minority"]:
            for image in item["images"]:
                self.assertTrue((Path(__file__).parents[1] / image.lstrip("/")).is_file(), image)
        c = self.begin("minority")
        self.assertEqual(c["series_total"], 6)
        for step in range(6):
            if step:
                self.next_question()
            for person, choice in zip(self.people, (0, 0, 1)):
                self.game.submit(person["token"], c["id"], choice, step)
            self.assertEqual([p["score"] for p in self.game.s["players"]], [0, 0, 0])
            self.assertEqual(c["results"]["standings"][self.people[2]["id"]], step+1)
        self.game.advance()
        self.assertEqual(self.game.s["players"][2]["score"], 7)
        self.assertEqual(len(self.game.s["history"]), 1)

    def test_geo_penalty_cumulative_and_final_hidden(self):
        c = self.begin("geo")
        total = self.game.s["settings"]["series_rounds"]["geo"]
        self.assertEqual(c["series_total"], total)
        for step in range(total):
            if step:
                self.next_question()
            answer = {"lat": c["content"]["lat"], "lng": c["content"]["lng"]}
            self.game.submit(self.people[0]["token"], c["id"], answer, step)
            self.game.submit(self.people[2]["token"], c["id"], {"lat": 0, "lng": 0}, step)
            self.game.advance()  # close early: Aap B placed no pin
            self.assertEqual(c["results"]["detail"][self.people[1]["id"]]["km"], GEO_TIMEOUT_KM)
            if step < total - 1:
                self.assertIn("standings", c["results"])
            else:
                self.assertNotIn("standings", c["results"])
            self.assertEqual([p["score"] for p in self.game.s["players"]], [0, 0, 0])
        reloaded = Game(self.path)
        self.assertEqual(reloaded.s["current"]["step_index"], total - 1)
        self.assertEqual(len(reloaded.s["current"]["rounds"]), total)
        self.game.advance()
        self.assertEqual(c["phase"], "results")
        self.assertEqual(c["results"]["detail"][self.people[1]["id"]]["total_km"], total*GEO_TIMEOUT_KM)
        self.assertEqual(self.game.s["players"][0]["score"], 7)
        self.assertEqual(len(self.game.s["history"]), 1)

    def test_award_show_reveal_order(self):
        self.game.join(self.game.s["room"], "Aap D")
        self.game.join(self.game.s["room"], "Aap E")
        for index, p in enumerate(self.game.s["players"]):
            p["score"] = 30-index*10
        steps = self.game.award_steps()
        self.assertEqual([s["rank"] for s in steps[:3]], [3, 2, 1])
        self.assertEqual([s["type"] for s in steps[3:7]],
                         ["last_two", "placement", "underaap", "full"])
        self.game.host_action("awards", {})
        self.assertEqual(self.game.s["awards_stage"], 0)
        self.game.host_action("awards", {})
        self.assertEqual(self.game.s["awards_stage"], 1)

    def test_default_schedule_has_one_full_game_each(self):
        order = schedule()
        self.assertEqual(order, ["auction", "perfect20", "auction", "rebus", "auction", "higherlower",
                                 "auction", "geo", "auction", "memory", "auction", "closest", "auction",
                                 "minority", "auction", "reaction", "auction"])
        for kind in ("perfect20", "rebus", "higherlower", "geo", "memory", "closest", "minority", "reaction"):
            self.assertEqual(order.count(kind), 1)

if __name__ == "__main__":
    unittest.main()
