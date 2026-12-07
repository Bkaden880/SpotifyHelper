"""Offline tests for the pure logic. Run with: python -m unittest"""

import unittest
from unittest import mock

import ai_service
import playlist_chat
import song_matcher


def track(name, artist, year="2000", track_id=None):
    return {
        "id": track_id or f"{name}-{artist}-{year}",
        "uri": f"spotify:track:{name}",
        "name": name,
        "artists": [artist],
        "release_date": f"{year}-01-01",
    }


class ParseSongLines(unittest.TestCase):
    def test_titles_that_start_with_digits_survive(self):
        songs = ai_service.parse_song_lines("1979 | The Smashing Pumpkins | 1995\n99 Problems | JAY-Z | 2003")
        self.assertEqual([s["title"] for s in songs], ["1979", "99 Problems"])
        self.assertEqual([s["year"] for s in songs], [1995, 2003])

    def test_list_markers_and_quotes_are_removed(self):
        songs = ai_service.parse_song_lines('1. 7 Rings | Ariana Grande | 2019\n- “Peaches” | PUSA | 1995\n2) "Loser" | Beck')
        self.assertEqual([s["title"] for s in songs], ["7 Rings", "Peaches", "Loser"])
        self.assertIsNone(songs[2]["year"])

    def test_annotated_artists_are_dropped_but_features_kept(self):
        songs = ai_service.parse_song_lines(
            "Blitzkrieg Bop | The Ramones (NY, but influential to CA/DC scene) | 1976\n"
            "Ice Cream | Raekwon (feat. Ghostface Killah) | 1995"
        )
        self.assertEqual([s["title"] for s in songs], ["Ice Cream"])

    def test_headers_and_junk_are_skipped(self):
        text = "Here you go:\nTitle | Artist | Year\n---|---|---\nLoser | Beck | 1993"
        self.assertEqual([s["title"] for s in ai_service.parse_song_lines(text)], ["Loser"])


class ProposeSongs(unittest.TestCase):
    def test_refusal_is_retried(self):
        replies = iter(["I'm sorry, but I can't fulfill that request.", "Loser | Beck | 1993"])
        with mock.patch.object(ai_service, "complete", lambda *args, **kwargs: next(replies)):
            self.assertEqual(ai_service.propose_songs("x", {}, 1)[0]["title"], "Loser")

    def test_gives_up_after_repeated_refusals(self):
        with mock.patch.object(ai_service, "complete", return_value="I can't help with that."):
            with self.assertRaises(RuntimeError):
                ai_service.propose_songs("x", {}, 1)


class ReviewSongs(unittest.TestCase):
    def review(self, reply):
        with mock.patch.object(ai_service, "complete", return_value=reply):
            return ai_service.review_songs("x", [track("a", "A"), track("b", "B"), track("c", "C")])

    def test_parses_numbers_to_remove(self):
        self.assertEqual(self.review("REMOVE: 1, 3"), {0, 2})

    def test_none_and_unparsable_replies_remove_nothing(self):
        self.assertEqual(self.review("REMOVE: NONE"), set())
        self.assertEqual(self.review("Song 2 seems fine to me."), set())

    def test_out_of_range_numbers_are_ignored(self):
        self.assertEqual(self.review("REMOVE: 2, 9"), {1})


class Matching(unittest.TestCase):
    def test_remaster_and_the_are_ignored(self):
        self.assertTrue(song_matcher._is_match(track("White Riot - Remastered", "The Clash"), "White Riot", "Clash"))

    def test_short_artist_name_does_not_match_inside_another(self):
        self.assertFalse(song_matcher._is_match(track("Rise", "Xmen"), "Rise", "X"))

    def test_verify_prefers_closest_year_and_rejects_far_ones(self):
        results = [track("White Riot", "The Clash", "2007", "new"), track("White Riot", "The Clash", "1977", "old")]
        with mock.patch.object(song_matcher, "search_tracks", return_value=results):
            self.assertEqual(song_matcher._verify(None, {"title": "White Riot", "artist": "Clash", "year": 1977})["id"], "old")
            self.assertIsNone(song_matcher._verify(None, {"title": "White Riot", "artist": "Clash", "year": 2025}))


class RelatedSongsIgnoreListener(unittest.TestCase):
    def test_no_taste_context_and_only_seed_excluded(self):
        captured = {}

        def fake_find(sp, request, listening_data, count, exclude=None):
            captured.update(listening_data=listening_data, exclude=exclude)
            return [track("B", "Y")], None

        seed = track("A", "X")
        data = {"top_artists": [{"name": "Someone"}], "top_tracks": [], "recent_tracks": []}
        with mock.patch.object(song_matcher, "find_songs", fake_find):
            song_matcher.find_related_songs(None, seed, data, 1)
        self.assertEqual(captured["listening_data"], {})
        self.assertEqual(captured["exclude"], [seed])

    def test_prompt_has_no_taste_line_without_listening_data(self):
        sent = {}

        def fake_complete(system, user, max_tokens):
            sent["user"] = user
            return "Loser | Beck | 1993"

        with mock.patch.object(ai_service, "complete", fake_complete):
            ai_service.propose_songs("x", {}, 1)
        self.assertNotIn("top artists", sent["user"])


class FindSongs(unittest.TestCase):
    """find_songs with the model and Spotify replaced by fakes."""

    def run_find(self, rounds, count, review=None, exclude=None, failing=()):
        """`rounds` is a list of proposal lists, each proposal a (title, artist) pair."""
        calls = iter(rounds)

        def propose(request, data, n, avoid):
            return [{"title": t, "artist": a, "year": 2000} for t, a in next(calls, [])]

        def verify(sp, song):
            if song["title"] in failing:
                raise RuntimeError("search failed")
            return track(song["title"], song["artist"])

        with mock.patch.object(song_matcher, "propose_songs", propose), \
             mock.patch.object(song_matcher, "_verify", verify), \
             mock.patch.object(song_matcher, "review_songs", review or (lambda request, tracks: set())):
            return song_matcher.find_songs(None, "x", {}, count, exclude=exclude)

    def test_artist_cap_prefers_variety(self):
        songs = [("a1", "A"), ("a2", "A"), ("a3", "A"), ("b1", "B"), ("c1", "C")]
        tracks, error = self.run_find([songs], 4)
        self.assertEqual([t["name"] for t in tracks], ["a1", "a2", "b1", "c1"])
        self.assertIsNone(error)

    def test_cap_is_relaxed_for_single_artist_requests(self):
        rounds = [[(f"a{i}", "A") for i in range(6)], [(f"a{i}", "A") for i in range(6, 12)]]
        tracks, _ = self.run_find(rounds, 5)
        self.assertEqual(len(tracks), 5)

    def test_reviewer_rejections_are_dropped(self):
        tracks, _ = self.run_find([[("good", "A"), ("bad", "B"), ("fine", "C")]], 2, review=lambda r, t: {1})
        self.assertEqual([t["name"] for t in tracks], ["good", "fine"])

    def test_one_failed_lookup_keeps_the_rest_of_the_round(self):
        tracks, error = self.run_find([[("ok1", "A"), ("boom", "B"), ("ok2", "C")]], 2, failing={"boom"})
        self.assertEqual([t["name"] for t in tracks], ["ok1", "ok2"])
        self.assertIsNone(error)  # the playlist is full, so the error is not reported

    def test_excluded_songs_are_skipped_even_under_another_id(self):
        known = [track("Heard It", "A", track_id="other-release")]
        tracks, _ = self.run_find([[("Heard It", "A"), ("New One", "B")]], 2, exclude=known)
        self.assertEqual([t["name"] for t in tracks], ["New One"])

    def test_rate_limit_stops_the_run_and_keeps_earlier_tracks(self):
        from spotify_service import SpotifyRateLimited

        rounds = iter([[("ok", "A")], [("later", "B")], [("never", "C")]])
        proposals = []

        def propose(request, data, n, avoid):
            proposals.append(n)
            return [{"title": t, "artist": a, "year": 2000} for t, a in next(rounds)]

        def verify(sp, song):
            if song["title"] != "ok":
                raise SpotifyRateLimited("Spotify is rate-limiting this app's searches. Try again in about 2 hours.")
            return track(song["title"], song["artist"])

        with mock.patch.object(song_matcher, "propose_songs", propose),              mock.patch.object(song_matcher, "_verify", verify),              mock.patch.object(song_matcher, "review_songs", lambda request, tracks: set()):
            tracks, error = song_matcher.find_songs(None, "x", {}, 3)
        self.assertEqual([t["name"] for t in tracks], ["ok"])
        self.assertIn("rate-limiting", error)
        self.assertEqual(len(proposals), 2)  # no third round once Spotify refuses searches

    def test_error_is_reported_when_short(self):
        def propose(*args):
            raise RuntimeError("model down")

        with mock.patch.object(song_matcher, "propose_songs", propose):
            tracks, error = song_matcher.find_songs(None, "x", {}, 3)
        self.assertEqual((tracks, error), ([], "model down"))


class PlaylistFilter(unittest.TestCase):
    tags = {
        "a": {"gender": ["female"], "language": ["spanish"], "genre": ["indie pop"]},
        "b": {"gender": ["male"], "language": ["english"], "genre": ["rock"]},
        "c": {"gender": ["unknown"], "language": [], "genre": []},
    }

    def matching(self, field, op, value):
        return [
            name for name in "abc"
            if playlist_chat._matches(track("s", name, "1995"), self.tags, {"field": field, "op": op, "value": value})
        ]

    def test_male_does_not_match_female(self):
        self.assertEqual(self.matching("gender", "has", "male"), ["b"])
        self.assertEqual(self.matching("gender", "lacks", "male"), ["a"])

    def test_genre_matches_whole_words(self):
        self.assertEqual(self.matching("genre", "has", "pop"), ["a"])

    def test_lacks_needs_a_known_value(self):
        self.assertEqual(self.matching("language", "lacks", "english"), ["a"])

    def test_year_comparisons(self):
        self.assertEqual(self.matching("year", "lte", "1999"), ["a", "b", "c"])
        self.assertEqual(self.matching("year", "gte", "2000"), [])


if __name__ == "__main__":
    unittest.main()
