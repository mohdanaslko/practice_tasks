"""
FlexValidator — Test suite
10+ test cases per supported type: string, number, email, url, date
"""

import pytest
from fastapi.testclient import TestClient

from main import app
from validator import validate

client = TestClient(app)


# ════════════════════════════════════════════════════════════════════════════
# Helpers
# ════════════════════════════════════════════════════════════════════════════

def ok(data, schema):
    r = validate(data, schema)
    assert r["valid"] is True,  f"Expected valid but got errors: {r['errors']}"
    assert r["errors"] == []

def fail(data, schema, *, containing: str = ""):
    r = validate(data, schema)
    assert r["valid"] is False, "Expected invalid but got valid"
    if containing:
        assert any(containing.lower() in e.lower() for e in r["errors"]), (
            f"Expected an error containing '{containing}', got: {r['errors']}"
        )


# ════════════════════════════════════════════════════════════════════════════
# STRING
# ════════════════════════════════════════════════════════════════════════════

class TestString:
    SCHEMA = {"name": {"type": "string", "required": True, "min": 2, "max": 10}}

    def test_valid_string(self):
        ok({"name": "Alice"}, self.SCHEMA)

    def test_exact_min_length(self):
        ok({"name": "Al"}, self.SCHEMA)

    def test_exact_max_length(self):
        ok({"name": "Abcdefghij"}, self.SCHEMA)

    def test_too_short(self):
        fail({"name": "A"}, self.SCHEMA, containing="at least 2")

    def test_too_long(self):
        fail({"name": "Abcdefghijk"}, self.SCHEMA, containing="at most 10")

    def test_required_missing(self):
        fail({}, self.SCHEMA, containing="required")

    def test_empty_string_treated_as_missing(self):
        fail({"name": ""}, self.SCHEMA, containing="required")

    def test_non_string_type(self):
        fail({"name": 123}, self.SCHEMA, containing="must be a string")

    def test_boolean_rejected(self):
        fail({"name": True}, self.SCHEMA, containing="must be a string")

    def test_optional_absent_is_ok(self):
        schema = {"bio": {"type": "string", "required": False, "max": 5}}
        ok({}, schema)

    def test_custom_min_message(self):
        schema = {"name": {"type": "string", "required": True, "min": 3,
                            "messages": {"min": "Name is too short!"}}}
        r = validate({"name": "Al"}, schema)
        assert "Name is too short!" in r["errors"]

    def test_unicode_length(self):
        # each emoji counts as one character
        ok({"name": "héllo"}, self.SCHEMA)


# ════════════════════════════════════════════════════════════════════════════
# NUMBER
# ════════════════════════════════════════════════════════════════════════════

class TestNumber:
    SCHEMA = {"age": {"type": "number", "required": True, "min": 18, "max": 120}}

    def test_valid_integer(self):
        ok({"age": 25}, self.SCHEMA)

    def test_valid_float(self):
        ok({"age": 18.5}, self.SCHEMA)

    def test_exact_min(self):
        ok({"age": 18}, self.SCHEMA)

    def test_exact_max(self):
        ok({"age": 120}, self.SCHEMA)

    def test_below_min(self):
        fail({"age": 17}, self.SCHEMA, containing=">= 18")

    def test_above_max(self):
        fail({"age": 121}, self.SCHEMA, containing="<= 120")

    def test_required_missing(self):
        fail({}, self.SCHEMA, containing="required")

    def test_string_rejected(self):
        fail({"age": "25"}, self.SCHEMA, containing="must be a number")

    def test_boolean_rejected(self):
        fail({"age": True}, self.SCHEMA, containing="must be a number")

    def test_none_treated_as_missing(self):
        fail({"age": None}, self.SCHEMA, containing="required")

    def test_zero_within_range(self):
        schema = {"score": {"type": "number", "required": True, "min": 0, "max": 100}}
        ok({"score": 0}, schema)

    def test_negative_numbers(self):
        schema = {"temp": {"type": "number", "required": True, "min": -50, "max": 50}}
        ok({"temp": -10}, schema)

    def test_custom_max_message(self):
        schema = {"age": {"type": "number", "required": True, "max": 100,
                           "messages": {"max": "Too old for this service."}}}
        r = validate({"age": 101}, schema)
        assert "Too old for this service." in r["errors"]


# ════════════════════════════════════════════════════════════════════════════
# EMAIL
# ════════════════════════════════════════════════════════════════════════════

class TestEmail:
    SCHEMA = {"email": {"type": "email", "required": True}}

    def test_simple_valid(self):
        ok({"email": "user@example.com"}, self.SCHEMA)

    def test_subdomain(self):
        ok({"email": "user@mail.example.co.uk"}, self.SCHEMA)

    def test_plus_addressing(self):
        ok({"email": "user+tag@example.com"}, self.SCHEMA)

    def test_numeric_local(self):
        ok({"email": "123@example.com"}, self.SCHEMA)

    def test_missing_at(self):
        fail({"email": "userexample.com"}, self.SCHEMA, containing="valid email")

    def test_missing_domain(self):
        fail({"email": "user@"}, self.SCHEMA, containing="valid email")

    def test_missing_tld(self):
        fail({"email": "user@example"}, self.SCHEMA, containing="valid email")

    def test_double_at(self):
        fail({"email": "user@@example.com"}, self.SCHEMA, containing="valid email")

    def test_spaces_rejected(self):
        fail({"email": "user @example.com"}, self.SCHEMA, containing="valid email")

    def test_empty_string(self):
        fail({"email": ""}, self.SCHEMA, containing="required")

    def test_required_missing(self):
        fail({}, self.SCHEMA, containing="required")

    def test_non_string(self):
        fail({"email": 42}, self.SCHEMA, containing="must be a string")

    def test_custom_message(self):
        schema = {"email": {"type": "email", "required": True,
                             "messages": {"format": "Bad email!"}}}
        r = validate({"email": "nope"}, schema)
        assert "Bad email!" in r["errors"]


# ════════════════════════════════════════════════════════════════════════════
# URL
# ════════════════════════════════════════════════════════════════════════════

class TestUrl:
    SCHEMA = {"site": {"type": "url", "required": True}}

    def test_http(self):
        ok({"site": "http://example.com"}, self.SCHEMA)

    def test_https(self):
        ok({"site": "https://example.com"}, self.SCHEMA)

    def test_with_path(self):
        ok({"site": "https://example.com/path/to/page"}, self.SCHEMA)

    def test_with_port(self):
        ok({"site": "http://localhost:8080"}, self.SCHEMA)

    def test_with_query_string(self):
        ok({"site": "https://example.com/search?q=hello"}, self.SCHEMA)

    def test_subdomain(self):
        ok({"site": "https://api.example.co.uk"}, self.SCHEMA)

    def test_no_scheme(self):
        fail({"site": "example.com"}, self.SCHEMA, containing="valid url")

    def test_ftp_rejected(self):
        fail({"site": "ftp://example.com"}, self.SCHEMA, containing="valid url")

    def test_empty_string(self):
        fail({"site": ""}, self.SCHEMA, containing="required")

    def test_required_missing(self):
        fail({}, self.SCHEMA, containing="required")

    def test_non_string(self):
        fail({"site": 123}, self.SCHEMA, containing="must be a string")

    def test_optional_absent(self):
        schema = {"website": {"type": "url", "required": False}}
        ok({}, schema)

    def test_custom_message(self):
        schema = {"site": {"type": "url", "required": True,
                            "messages": {"format": "Not a real URL."}}}
        r = validate({"site": "bad-url"}, schema)
        assert "Not a real URL." in r["errors"]


# ════════════════════════════════════════════════════════════════════════════
# DATE
# ════════════════════════════════════════════════════════════════════════════

class TestDate:
    SCHEMA = {"dob": {"type": "date", "required": True}}

    def test_valid_iso(self):
        ok({"dob": "1990-01-15"}, self.SCHEMA)

    def test_year_boundary(self):
        ok({"dob": "2000-02-29"}, self.SCHEMA)  # 2000 is a leap year

    def test_end_of_year(self):
        ok({"dob": "2023-12-31"}, self.SCHEMA)

    def test_wrong_delimiter(self):
        fail({"dob": "1990/01/15"}, self.SCHEMA, containing="valid date")

    def test_dd_mm_yyyy_rejected(self):
        fail({"dob": "15-01-1990"}, self.SCHEMA, containing="valid date")

    def test_partial_date(self):
        fail({"dob": "1990-01"}, self.SCHEMA, containing="valid date")

    def test_non_existent_date(self):
        fail({"dob": "2023-02-30"}, self.SCHEMA, containing="valid date")

    def test_empty_string(self):
        fail({"dob": ""}, self.SCHEMA, containing="required")

    def test_required_missing(self):
        fail({}, self.SCHEMA, containing="required")

    def test_non_string(self):
        fail({"dob": 20231231}, self.SCHEMA, containing="iso date format")

    def test_custom_format(self):
        schema = {"appt": {"type": "date", "required": True, "format": "%d/%m/%Y"}}
        ok({"appt": "25/12/2024"}, schema)

    def test_custom_format_wrong_input(self):
        schema = {"appt": {"type": "date", "required": True, "format": "%d/%m/%Y"}}
        fail({"appt": "2024-12-25"}, schema, containing="valid date")

    def test_custom_message(self):
        schema = {"dob": {"type": "date", "required": True,
                           "messages": {"format": "Use YYYY-MM-DD please."}}}
        r = validate({"dob": "bad"}, schema)
        assert "Use YYYY-MM-DD please." in r["errors"]


# ════════════════════════════════════════════════════════════════════════════
# MIXED / INTEGRATION
# ════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    SCHEMA = {
        "name":    {"type": "string",  "required": True,  "min": 2, "max": 50},
        "email":   {"type": "email",   "required": True},
        "age":     {"type": "number",  "required": True,  "min": 18, "max": 120},
        "website": {"type": "url",     "required": False},
        "dob":     {"type": "date",    "required": False},
    }

    def test_all_valid(self):
        ok({
            "name": "Alice",
            "email": "alice@example.com",
            "age": 30,
            "website": "https://alice.dev",
            "dob": "1994-06-15",
        }, self.SCHEMA)

    def test_optional_fields_absent(self):
        ok({"name": "Bob", "email": "bob@x.com", "age": 25}, self.SCHEMA)

    def test_multiple_errors_returned(self):
        r = validate({"name": "A", "email": "bad", "age": 10}, self.SCHEMA)
        assert r["valid"] is False
        assert len(r["errors"]) >= 3

    def test_unknown_type_produces_error(self):
        r = validate({"x": "y"}, {"x": {"type": "hexadecimal"}})
        assert r["valid"] is False
        assert any("unknown type" in e.lower() for e in r["errors"])

    def test_api_endpoint_valid(self):
        resp = client.post("/validate", json={
            "schema": {
                "name": {"type": "string", "required": True, "min": 2, "max": 50},
                "email": {"type": "email", "required": True},
            },
            "data": {"name": "Alice", "email": "alice@example.com"},
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["valid"] is True
        assert body["errors"] == []

    def test_api_endpoint_invalid(self):
        resp = client.post("/validate", json={
            "schema": {"age": {"type": "number", "required": True, "min": 18}},
            "data": {"age": 10},
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["valid"] is False
        assert len(body["errors"]) == 1

    def test_health_endpoint(self):
        assert client.get("/health").json() == {"status": "ok"}

    def test_example_endpoint(self):
        resp = client.get("/example")
        assert resp.status_code == 200
        assert "schema" in resp.json()