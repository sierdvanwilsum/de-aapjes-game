import copy
import unittest

from api import index as api
from engine import default_state


class StatelessApiTests(unittest.TestCase):
    def setUp(self):
        self.store = None
        self.original_rpc = api._rpc

        def fake_rpc(name, payload):
            if name == "aapjes_load_state":
                if self.store is None:
                    self.store = {
                        "room_id": payload["p_room_id"],
                        "revision": payload["p_initial_state"]["revision"],
                        "state": copy.deepcopy(payload["p_initial_state"]),
                    }
                return copy.deepcopy(self.store)
            if name == "aapjes_commit_state":
                if payload["p_expected_revision"] != self.store["revision"]:
                    return False
                self.store["state"] = copy.deepcopy(payload["p_state"])
                self.store["revision"] = payload["p_state"]["revision"]
                return True
            raise AssertionError("Unexpected RPC: " + name)

        api._rpc = fake_rpc

    def tearDown(self):
        api._rpc = self.original_rpc

    def test_load_and_persist_game_state_across_invocations(self):
        loaded = api.load_state()
        game = api.Game(initial_state=loaded["state"])
        player = game.join(game.s["room"], "Aap")
        self.assertTrue(api.save_state(loaded["room_id"], loaded["revision"], game.s))

        reloaded = api.load_state()
        restored = api.Game(initial_state=reloaded["state"])
        self.assertEqual(restored.player(player["token"])["name"], "Aap")
        self.assertEqual(reloaded["revision"], game.s["revision"])

    def test_compare_and_swap_rejects_stale_revision(self):
        loaded = api.load_state()
        other = copy.deepcopy(loaded["state"])
        other["revision"] += 1
        self.store["state"] = other
        self.store["revision"] = other["revision"]
        candidate = copy.deepcopy(loaded["state"])
        candidate["revision"] += 1
        self.assertFalse(api.save_state(loaded["room_id"], loaded["revision"], candidate))

    def test_media_paths_are_restricted_to_known_roots(self):
        key, relative = api._source_media_path("/bronmateriaal/locaties/aap.m4v")
        self.assertEqual(key, "bronmateriaal/locaties/aap.m4v")
        self.assertEqual(relative, "aap.m4v")
        self.assertEqual(api._source_media_path("/etc/passwd"), (None, None))
        self.assertEqual(api._source_media_path("/uploads/../host-pin.txt")[0], "uploads/../host-pin.txt")

    def test_public_tv_media_only_contains_current_reveal(self):
        game = api.Game(initial_state=default_state())
        game.s["current"] = {"kind": "rebus", "phase": "intro", "content": {
            "image": "/uploads/rebus.png", "caption_image": "/uploads/antwoord.png"}}
        self.assertNotIn("/uploads/rebus.png", api._public_game_media_paths(game))
        self.assertNotIn("/uploads/antwoord.png", api._public_game_media_paths(game))
        game.s["current"]["phase"] = "active"
        self.assertIn("/uploads/rebus.png", api._public_game_media_paths(game))
        self.assertNotIn("/uploads/antwoord.png", api._public_game_media_paths(game))
        game.s["current"]["phase"] = "results"
        self.assertIn("/uploads/antwoord.png", api._public_game_media_paths(game))


    def test_compact_geo_media_becomes_public_during_preview(self):
        game = api.Game(initial_state=default_state())
        game.s["current"] = {"kind": "geo", "phase": "intro",
                             "content": {"tv_video": "/uploads/geo-tv.mp4"}}
        self.assertNotIn("/uploads/geo-tv.mp4", api._public_game_media_paths(game))
        game.s["current"]["phase"] = "preview"
        self.assertIn("/uploads/geo-tv.mp4", api._public_game_media_paths(game))


if __name__ == "__main__":
    unittest.main()
