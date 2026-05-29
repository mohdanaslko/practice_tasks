"""
test_password_strength.py
--------------------------
Comprehensive test suite for password_strength.check_password().
Covers normal cases, edge cases, error cases, and the convenience helpers.
"""

import pytest
from main import (
    check_password,
    get_rating,
    get_score,
    COMMON_PASSWORDS,
    PasswordResult,
)


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════

def result(pw: str) -> PasswordResult:
    return check_password(pw)


# ═══════════════════════════════════════════════════════════════════════════
# 1. SCORING — length criterion
# ═══════════════════════════════════════════════════════════════════════════

class TestLengthScoring:

    def test_length_below_8_gives_0_length_points(self):
        r = result("Ab1!")          # 4 chars — fails min length
        assert not r.has_min_length
        assert not r.has_good_length

    def test_length_exactly_8_gives_1_point(self):
        r = result("Ab1!Ab1!")      # exactly 8 chars
        assert r.has_min_length
        assert not r.has_good_length

    def test_length_exactly_12_gives_2_points(self):
        r = result("Ab1!Ab1!Ab1!")  # exactly 12 chars
        assert r.has_min_length
        assert r.has_good_length

    def test_length_above_12_still_gives_2_points(self):
        r = result("Ab1!Ab1!Ab1!Ab1!")  # 16 chars
        assert r.has_good_length


# ═══════════════════════════════════════════════════════════════════════════
# 2. SCORING — character variety
# ═══════════════════════════════════════════════════════════════════════════

class TestCharacterVariety:

    def test_uppercase_detected(self):
        assert result("HELLO").has_uppercase is True

    def test_no_uppercase_detected(self):
        assert result("hello").has_uppercase is False

    def test_lowercase_detected(self):
        assert result("hello").has_lowercase is True

    def test_no_lowercase_detected(self):
        assert result("HELLO").has_lowercase is False

    def test_number_detected(self):
        assert result("pass1").has_number is True

    def test_no_number_detected(self):
        assert result("passABC!").has_number is False

    def test_special_char_detected(self):
        assert result("pass!").has_special is True

    def test_no_special_char_detected(self):
        assert result("passABC1").has_special is False

    def test_all_variety_flags_set_for_strong_password(self):
        r = result("Tr0ub4dor&3!")
        assert r.has_uppercase
        assert r.has_lowercase
        assert r.has_number
        assert r.has_special


# ═══════════════════════════════════════════════════════════════════════════
# 3. COMMON PASSWORD DETECTION
# ═══════════════════════════════════════════════════════════════════════════

class TestCommonPasswordDetection:

    def test_common_password_flagged(self):
        assert result("password").is_not_common is False

    def test_common_password_case_insensitive(self):
        assert result("PASSWORD").is_not_common is False

    def test_non_common_password_passes(self):
        assert result("xK9#mQ2@wLpZ").is_not_common is True

    def test_common_passwords_list_not_empty(self):
        assert len(COMMON_PASSWORDS) >= 10


# ═══════════════════════════════════════════════════════════════════════════
# 4. RATINGS — Weak / Fair / Good / Strong
# ═══════════════════════════════════════════════════════════════════════════

class TestRatings:

    def test_weak_rating_score_0(self):
        # Empty string: no length, no variety, may be "common" — score 0
        r = result("")
        assert r.score <= 2
        assert r.rating == "Weak"

    def test_weak_rating_very_short(self):
        assert result("ab").rating == "Weak"

    def test_fair_rating(self):
        # "abc12345" — length>=8(+1), lower(+1), number(+1), not common(+1) = 4
        r = result("abc12345")
        assert r.rating == "Fair"
        assert r.score in (3, 4)

    def test_good_rating(self):
        # length>=8(+1), upper(+1), lower(+1), number(+1), special(+1), not common(+1) = 6
        r = result("Hello1!")
        assert r.rating in ("Good", "Fair")   # depends on length
        # Build a definitive Good: 7-char unique mixed-case+num+special is score 5
        r2 = result("Hello1!X")   # 8 chars — score = 1+1+1+1+1+1 = 6 → Good
        assert r2.rating == "Good"
        assert r2.score == 6

    def test_strong_rating(self):
        r = result("Tr0ub4dor&3!")   # 12 chars, all variety, not common → score 7
        assert r.rating == "Strong"
        assert r.score == 7

    def test_score_ceiling_is_7(self):
        # Even a 100-char password should not exceed 7
        r = result("Aa1!" * 25)
        assert r.score <= 7


# ═══════════════════════════════════════════════════════════════════════════
# 5. FEEDBACK MESSAGES
# ═══════════════════════════════════════════════════════════════════════════

class TestFeedback:

    def test_feedback_for_short_password(self):
        r = result("hi")
        assert any("short" in tip.lower() for tip in r.feedback)

    def test_feedback_for_missing_uppercase(self):
        r = result("hello123!")
        assert any("uppercase" in tip.lower() for tip in r.feedback)

    def test_feedback_for_missing_lowercase(self):
        r = result("HELLO123!")
        assert any("lowercase" in tip.lower() for tip in r.feedback)

    def test_feedback_for_missing_number(self):
        r = result("HelloWorld!")
        assert any("number" in tip.lower() for tip in r.feedback)

    def test_feedback_for_missing_special(self):
        r = result("HelloWorld1")
        assert any("special" in tip.lower() for tip in r.feedback)

    def test_feedback_for_common_password(self):
        r = result("password")
        assert any("common" in tip.lower() for tip in r.feedback)

    def test_no_negative_feedback_for_strong_password(self):
        r = result("Tr0ub4dor&3!")
        # Only positive feedback expected
        assert len(r.feedback) == 1
        assert "great" in r.feedback[0].lower()

    def test_feedback_is_list(self):
        r = result("abc")
        assert isinstance(r.feedback, list)


# ═══════════════════════════════════════════════════════════════════════════
# 6. RESULT OBJECT API
# ═══════════════════════════════════════════════════════════════════════════

class TestPasswordResultAPI:

    def test_is_strong_true_for_strong(self):
        assert result("Tr0ub4dor&3!").is_strong() is True

    def test_is_strong_false_for_weak(self):
        assert result("abc").is_strong() is False

    def test_passed_true_for_fair_and_above(self):
        assert result("abc12345").passed() is True

    def test_passed_false_for_weak(self):
        assert result("ab").passed() is False

    def test_str_representation_contains_rating(self):
        r = result("Tr0ub4dor&3!")
        assert "Strong" in str(r)

    def test_str_representation_masks_password(self):
        pw = "Secret1!"
        r = result(pw)
        assert pw not in str(r)
        assert "*" * len(pw) in str(r)

    def test_result_is_password_result_instance(self):
        assert isinstance(result("Hello1!"), PasswordResult)


# ═══════════════════════════════════════════════════════════════════════════
# 7. CONVENIENCE HELPERS
# ═══════════════════════════════════════════════════════════════════════════

class TestConvenienceHelpers:

    def test_get_rating_returns_string(self):
        assert isinstance(get_rating("Hello1!"), str)

    def test_get_rating_matches_check_password(self):
        pw = "Tr0ub4dor&3!"
        assert get_rating(pw) == check_password(pw).rating

    def test_get_score_returns_int(self):
        assert isinstance(get_score("Hello1!"), int)

    def test_get_score_matches_check_password(self):
        pw = "Tr0ub4dor&3!"
        assert get_score(pw) == check_password(pw).score


# ═══════════════════════════════════════════════════════════════════════════
# 8. ERROR / EDGE CASES
# ═══════════════════════════════════════════════════════════════════════════

class TestEdgeAndErrorCases:

    def test_empty_string_does_not_crash(self):
        # Empty string: no length points, no variety points, but IS "not common" → score 1
        r = result("")
        assert r.rating == "Weak"
        assert r.score == 1   # only "not common" point

    def test_whitespace_only_password(self):
        r = result("        ")   # 8 spaces — meets length, but no variety
        assert r.has_min_length is True
        assert r.has_uppercase is False

    def test_spaces_count_as_special_chars(self):
        # Spaces are non-alphanumeric, so they qualify as special chars
        r = result("Hello 1!")
        assert r.has_special is True

    def test_unicode_characters_accepted(self):
        r = result("Héllo1!")    # accented char counts as special
        assert isinstance(r, PasswordResult)

    def test_very_long_password_does_not_crash(self):
        r = result("Aa1!" * 100)
        assert isinstance(r, PasswordResult)

    def test_non_string_raises_type_error(self):
        with pytest.raises(TypeError):
            check_password(12345)

    def test_none_raises_type_error(self):
        with pytest.raises(TypeError):
            check_password(None)

    def test_list_raises_type_error(self):
        with pytest.raises(TypeError):
            check_password(["p", "a", "s", "s"])

    def test_common_password_mixed_case_still_flagged(self):
        # "PaSsWoRd" normalises to "password" which is common
        r = result("PaSsWoRd")
        assert r.is_not_common is False

    def test_score_never_negative(self):
        assert result("").score >= 0