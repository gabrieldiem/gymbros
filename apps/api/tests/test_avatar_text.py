"""What can stand in for a profile picture: up to two characters, as a person counts them."""

import pytest

from services.avatar_text import clean_avatar_text, count_characters
from services.errors import InvalidAvatarText


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("👍🏽", 1),  # skin tone
        ("👨‍👩‍👧‍👦", 1),  # family: four people joined
        ("🇦🇷🇪🇸", 2),  # flags: two regional indicators each
        ("1️⃣", 1),  # keycap: a variation selector and a combining mark
        (
            "\U0001f3f4\U000e0067\U000e0062\U000e0065\U000e006e\U000e0067\U000e007f",
            1,
        ),  # England: tag sequence
    ],
)
def test_counting_characters_as_a_person_does(text, expected):
    assert count_characters(text) == expected


@pytest.mark.parametrize("text", ["gd", "👨‍👩‍👧‍👦🇦🇷"])
def test_up_to_two_characters_are_kept_as_typed(text):
    assert clean_avatar_text(text) == text


def test_spaces_around_are_dropped():
    assert clean_avatar_text("  🔥 ") == "🔥"


@pytest.mark.parametrize("text", ["abc", "a\nb", "\u200d"])
def test_anything_else_is_refused(text):
    with pytest.raises(InvalidAvatarText):
        clean_avatar_text(text)


def test_a_very_long_single_character_is_refused():
    with pytest.raises(InvalidAvatarText):
        clean_avatar_text("a" + "\u0301" * 40)
