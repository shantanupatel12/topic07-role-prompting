import llm
from delta import compare, metrics, reading_grade


def test_delta_measures_each_role(fake):
    def reply(messages):
        return "Use MFA." if "reviewer" in messages[0]["content"] else "Lock the door well."

    result = compare("task", ["mfa"], fake(reply), llm.Steps())
    assert result["reviewer"]["jargon"] == 1 and result["teacher"]["jargon"] == 0


def test_partial_words_are_not_jargon():
    assert metrics("The salty sea.", ["salt"])["jargon"] == 0


def test_reading_grade_rises_with_complexity():
    easy = "The cat sat. The dog ran."
    hard = "Authentication necessitates comprehensive cryptographic verification procedures."
    assert reading_grade(hard) > reading_grade(easy) + 8
