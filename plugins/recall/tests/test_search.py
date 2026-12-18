import unittest

import _path  # noqa: F401
from history import search
from history.transcripts import Exchange, Session


def session(sid, *pairs, title=""):
    exchanges = [Exchange(i, p, i, "/w", replies=[r]) for i, (p, r) in enumerate(pairs, 1)]
    return Session(sid, title, "/w", exchanges)


class TestSearch(unittest.TestCase):
    def prompts(self, sessions, *terms):
        return [m.exchange.prompt for m in search.search(sessions, list(terms))]

    def test_matches_the_start_of_words(self):
        found = search.pattern("auth")
        for text in ("Authentication", "the auth.py file", "user_auth"):
            self.assertTrue(found.search(text), text)
        self.assertFalse(found.search("oauth"))

    def test_phrases_and_symbols(self):
        self.assertTrue(search.pattern("session expired").search("Session\n expired"))
        self.assertTrue(search.pattern(".env").search("edit .env now"))
        self.assertFalse(search.pattern("a.b").search("axb"))
        self.assertTrue(search.pattern("登录").search("修复登录问题"))

    def test_rare_terms_rank_higher(self):
        s = session("a", ("api one", ""), ("api two", ""), ("webhook", ""), ("api three", ""))
        self.assertEqual(self.prompts([s], "api", "webhook")[0], "webhook")

    def test_question_ranks_above_reply(self):
        s = session("a", ("other", "about redis"), ("redis setup", "done"))
        self.assertEqual(self.prompts([s], "redis"), ["redis setup", "other"])

    def test_title_counts(self):
        s = session("a", ("yes", "ok"), title="Redis cache")
        self.assertEqual(self.prompts([s], "redis"), ["yes"])

    def test_newest_first_when_equal(self):
        s = session("a", ("redis 1", ""), ("redis 2", ""))
        self.assertEqual(self.prompts([s], "redis"), ["redis 2", "redis 1"])

    def test_one_session_does_not_fill_the_list(self):
        long = session("a", *((f"redis {i}", "") for i in range(6)))
        matches = search.search([long, session("b", ("x", "redis"))], ["redis"])
        self.assertEqual([m.session.id for m in search.best(matches, 8)], ["a", "a", "a", "b"])

    def test_excerpt(self):
        text = "a " * 200 + "needle " + "b " * 200
        cut = search.excerpt(text, ["missing", "needle"], 60)
        self.assertIn("needle", cut)
        self.assertTrue(cut.startswith("...") and cut.endswith("..."))
        self.assertLessEqual(len(cut), 66)
        self.assertEqual(search.excerpt("short\ntext", [], 60), "short text")


if __name__ == "__main__":
    unittest.main()
