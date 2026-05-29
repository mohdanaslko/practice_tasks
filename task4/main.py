"""
password_strength.py
--------------------
A score-based password strength checker that evaluates passwords
and provides actionable feedback.

Scoring rules:
    Length >= 8         +1
    Length >= 12        +2  (cumulative with the +1 above)
    Has uppercase       +1
    Has lowercase       +1
    Has number          +1
    Has special char    +1
    Not a common pwd    +1

Rating thresholds:
    0-2  → Weak
    3-4  → Fair
    5-6  → Good
    7    → Strong
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List

# ---------------------------------------------------------------------------
# Common passwords list
# ---------------------------------------------------------------------------
COMMON_PASSWORDS: set[str] = {
    "password", "password1", "password123",
    "123456", "1234567", "12345678", "123456789", "1234567890",
    "qwerty", "qwerty123", "qwertyuiop",
    "abc123", "abcdef", "abcd1234",
    "iloveyou", "admin", "admin123",
    "letmein", "welcome", "welcome1",
    "monkey", "dragon", "master",
    "sunshine", "princess", "shadow",
    "superman", "batman", "football",
    "pass", "pass123", "passw0rd",
    "111111", "222222", "000000",
    "login", "test", "test123",
    "guest", "guest123", "root",
    "changeme", "default", "secret",
    "hello", "hello123", "mustang",
}

# ---------------------------------------------------------------------------
# Rating bands
# ---------------------------------------------------------------------------
_RATINGS = [
    (7, "Strong"),
    (5, "Good"),
    (3, "Fair"),
    (0, "Weak"),
]


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------
@dataclass
class PasswordResult:
    """Returned by :func:`check_password`."""
    password: str
    score: int
    rating: str
    feedback: List[str] = field(default_factory=list)

    # Individual criterion flags (useful for programmatic consumption)
    has_min_length: bool = False       # length >= 8
    has_good_length: bool = False      # length >= 12
    has_uppercase: bool = False
    has_lowercase: bool = False
    has_number: bool = False
    has_special: bool = False
    is_not_common: bool = False

    def is_strong(self) -> bool:
        return self.rating == "Strong"

    def passed(self) -> bool:
        """True when rating is at least Fair (score >= 3)."""
        return self.score >= 3

    def __str__(self) -> str:
        lines = [
            f"Password : {'*' * len(self.password)}",
            f"Score    : {self.score}/7",
            f"Rating   : {self.rating}",
        ]
        if self.feedback:
            lines.append("Feedback :")
            for tip in self.feedback:
                lines.append(f"  • {tip}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Core function
# ---------------------------------------------------------------------------
def check_password(password: str) -> PasswordResult:
    """
    Evaluate *password* and return a :class:`PasswordResult`.

    Parameters
    ----------
    password:
        The plaintext password string to evaluate.

    Returns
    -------
    PasswordResult
        Contains the numeric score (0-7), a rating label, a list of
        improvement tips, and individual boolean flags for each criterion.

    Raises
    ------
    TypeError
        If *password* is not a string.
    """
    if not isinstance(password, str):
        raise TypeError(f"password must be str, got {type(password).__name__!r}")

    score = 0
    feedback: list[str] = []

    # ── Length ──────────────────────────────────────────────────────────────
    length = len(password)
    has_min_length = length >= 8
    has_good_length = length >= 12

    if has_good_length:
        score += 2          # includes the +1 for >= 8 as well as the +1 for >= 12
    elif has_min_length:
        score += 1
    else:
        feedback.append(
            f"Password is too short ({length} chars). Use at least 8 characters."
        )

    # ── Character variety ────────────────────────────────────────────────────
    has_uppercase = bool(re.search(r"[A-Z]", password))
    has_lowercase = bool(re.search(r"[a-z]", password))
    has_number    = bool(re.search(r"\d", password))
    has_special   = bool(re.search(r"[^A-Za-z0-9]", password))

    if has_uppercase:
        score += 1
    else:
        feedback.append("Add uppercase letters (A-Z) to strengthen the password.")

    if has_lowercase:
        score += 1
    else:
        feedback.append("Add lowercase letters (a-z) to strengthen the password.")

    if has_number:
        score += 1
    else:
        feedback.append("Include at least one number (0-9).")

    if has_special:
        score += 1
    else:
        feedback.append("Include at least one special character (e.g. !@#$%^&*).")

    # ── Common password check ────────────────────────────────────────────────
    is_not_common = password.lower() not in COMMON_PASSWORDS

    if is_not_common:
        score += 1
    else:
        feedback.append(
            "This is a commonly used password. Choose something more unique."
        )

    # ── Rating ───────────────────────────────────────────────────────────────
    rating = next(label for threshold, label in _RATINGS if score >= threshold)

    # Positive reinforcement when no issues found
    if not feedback:
        feedback.append("Great password! No obvious weaknesses detected.")

    return PasswordResult(
        password=password,
        score=score,
        rating=rating,
        feedback=feedback,
        has_min_length=has_min_length,
        has_good_length=has_good_length,
        has_uppercase=has_uppercase,
        has_lowercase=has_lowercase,
        has_number=has_number,
        has_special=has_special,
        is_not_common=is_not_common,
    )

#print(check_password("MohdAnaslko954.!"))  # Print the result in a readable format
# ---------------------------------------------------------------------------
# Convenience helper
# ---------------------------------------------------------------------------
def get_rating(password: str) -> str:
    """Return only the rating string for *password*."""
    return check_password(password).rating


def get_score(password: str) -> int:
    """Return only the numeric score (0-7) for *password*."""
    return check_password(password).score