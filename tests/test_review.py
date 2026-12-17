from segue import review


def words(*ws):
    return [{"w": w, "s": i, "e": i + 1} for i, w in enumerate(ws)]


def test_unusual_flags_unknown_words_once_and_ignores_punctuation():
    assert review.unusual(words("Hello,", "Priy", "Priy.", "and", "world")) == ["priy"]


def test_ask_fixes_keeps_blank_answers():
    answers = iter(["Priya", ""])
    fixes = review.ask_fixes(words("Priy", "zorbix"), ask=lambda _: next(answers))
    assert fixes == {"priy": "Priya"}


def test_ask_fixes_asks_nothing_when_all_words_known():
    def boom(_):
        raise AssertionError("asked")
    assert review.ask_fixes(words("hello", "world"), ask=boom) == {}
