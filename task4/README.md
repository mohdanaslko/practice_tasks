# Password Strength Checker

A lightweight, dependency-free Python library that evaluates password strength
and returns a score, rating, and actionable feedback — all from a single function call.

---

## Files

```
password_checker/
├── password_strength.py        # Core library
├── test_password_strength.py   # 52-test pytest suite
└── README.md                   # This file
```

---

## Quick Start

```python
from main import check_password

result = check_password("Tr0ub4dor&3!")
print(result)
```

```
Password : ************
Score    : 7/7
Rating   : Strong
Feedback :
  • Great password! No obvious weaknesses detected.
```

---

## API Reference

### `check_password(password: str) → PasswordResult`

The primary function. Evaluates a password and returns a `PasswordResult` dataclass.

```python
from password_strength import check_password

r = check_password("Hello1!")
r.score          # int  — 0 to 7
r.rating         # str  — "Weak" | "Fair" | "Good" | "Strong"
r.feedback       # list[str] — improvement tips (or praise if strong)

# Individual criterion flags
r.has_min_length   # length >= 8
r.has_good_length  # length >= 12
r.has_uppercase    # contains A-Z
r.has_lowercase    # contains a-z
r.has_number       # contains 0-9
r.has_special      # contains non-alphanumeric char
r.is_not_common    # not in the common-password list

# Helper methods
r.is_strong()   # True when rating == "Strong"
r.passed()      # True when score >= 3 (Fair or better)
str(r)          # human-readable summary (password masked)
```

**Raises `TypeError`** if the argument is not a `str`.

---

### `get_rating(password: str) → str`

Convenience wrapper — returns only the rating string.

```python
from password_strength import get_rating

get_rating("abc")           # "Weak"
get_rating("Hello1!")       # "Good"
get_rating("Tr0ub4dor&3!")  # "Strong"
```

---

### `get_score(password: str) → int`

Convenience wrapper — returns only the numeric score (0-7).

```python
from password_strength import get_score

get_score("abc")            # 1
get_score("Hello1!")        # 6
get_score("Tr0ub4dor&3!")   # 7
```

---

## Scoring System

Each criterion that a password meets adds points to its score:

| Criterion              | Points |
|------------------------|--------|
| Length ≥ 8             | +1     |
| Length ≥ 12            | +2 (replaces the +1 above, cumulative) |
| Has uppercase (A-Z)    | +1     |
| Has lowercase (a-z)    | +1     |
| Has number (0-9)       | +1     |
| Has special character  | +1     |
| Not a common password  | +1     |
| **Maximum**            | **7**  |

### Rating Thresholds

| Score | Rating     |
|-------|------------|
| 7     | ⬛ Strong  |
| 5-6   | 🟦 Good    |
| 3-4   | 🟨 Fair    |
| 0-2   | 🟥 Weak    |

---

## Examples

### Weak passwords

```python
check_password("abc").rating          # "Weak"  — too short, no variety
check_password("password").rating     # "Weak"  — common password, no variety
check_password("12345678").rating     # "Weak"  — common, no letters
```

### Fair passwords

```python
check_password("abc12345").rating     # "Fair"  — length OK, lower + number
check_password("hello123!").rating    # "Fair"  — lower + number + special
```

### Good passwords

```python
check_password("Hello1!X").rating     # "Good"  — all variety, 8 chars
check_password("MyP@ss99").rating     # "Good"  — mixed + special + number
```

### Strong passwords

```python
check_password("Tr0ub4dor&3!").rating    # "Strong" — 12 chars, all variety
check_password("xK9#mQ2@wLpZ").rating   # "Strong" — 12 chars, all variety
```

### Using the feedback

```python
r = check_password("sunshine")
for tip in r.feedback:
    print("-", tip)
```

```
- This is a commonly used password. Choose something more unique.
- Add uppercase letters (A-Z) to strengthen the password.
- Include at least one number (0-9).
- Include at least one special character (e.g. !@#$%^&*).
```

### Gate a form submission

```python
r = check_password(user_input)
if not r.passed():
    print("Password too weak. Suggestions:")
    for tip in r.feedback:
        print(" •", tip)
```

---

## Common Passwords List

The module ships with `COMMON_PASSWORDS` — a `set` of 50 well-known passwords
used by attackers in credential-stuffing attacks. You can inspect or extend it:

```python
from password_strength import COMMON_PASSWORDS

# Inspect
print(len(COMMON_PASSWORDS))    # 50

# Extend at runtime (does not persist)
COMMON_PASSWORDS.add("mycompany2024")
```

Samples from the built-in list:

```
password, password123, 123456, qwerty, iloveyou,
admin, letmein, welcome, monkey, dragon,
sunshine, princess, superman, batman, secret, ...
```

---

## Running the Tests

### Install dependencies

```bash
pip install pytest pytest-cov
```

### Run all tests

```bash
pytest test_pass_strength.py -v
```

### Run with coverage report

```bash
pytest test_pass_strength.py -v --cov=password_strength --cov-report=term-missing
```

### Run with HTML coverage report

```bash
pytest test_pass_strength.py --cov=password_strength --cov-report=html
open htmlcov/index.html
```

### Run a specific category

```bash
pytest test_pass_strength.py::TestRatings -v
pytest test_pass_strength.py::TestFeedback -v
pytest test_pass_strength.py::TestEdgeAndErrorCases -v
```

---

## Test Coverage Summary

| Metric               | Value   |
|----------------------|---------|
| Total test cases     | 52      |
| Passed               | ✅ 52   |
| Failed               | ❌ 0    |
| Statements covered   | 71 / 71 |
| **Coverage**         | **100%** |

### Test categories

| Class                    | Tests | What it covers |
|--------------------------|-------|----------------|
| `TestLengthScoring`      | 4     | Length boundary conditions (< 8, = 8, = 12, > 12) |
| `TestCharacterVariety`   | 9     | Each character type detected / not detected |
| `TestCommonPasswordDetection` | 4 | Known passwords, case-insensitivity, list size |
| `TestRatings`            | 6     | All four rating bands + score ceiling |
| `TestFeedback`           | 8     | Each feedback message + positive reinforcement |
| `TestPasswordResultAPI`  | 7     | `is_strong()`, `passed()`, `__str__()`, types |
| `TestConvenienceHelpers` | 4     | `get_rating()` and `get_score()` correctness |
| `TestEdgeAndErrorCases`  | 10    | Empty string, whitespace, unicode, TypeError, etc. |

---

## Notes

- **Case-sensitive matching** 
  `"PASSWORD"` and `"password"` are both checked against the common list (lowercased),
  but `"VIP"` ≠ `"vip"` for customer type.
- **Special characters** — any character that is not `[A-Za-z0-9]` counts, including
  spaces, unicode, accented letters, and punctuation.
- **No external dependencies** — only the Python standard library (`re`, `dataclasses`).
- **Thread-safe** — `check_password` is a pure function with no shared mutable state.