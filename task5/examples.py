"""
Example Usage — URL Shortener Service
======================================
Start the server first:
    uvicorn main:app --reload --port 8000

Then run this script:
    python examples.py
"""

import json
import time
import urllib.request
import urllib.error

BASE = "http://localhost:8000"


def post(path: str, body: dict) -> dict:
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def get(path: str, follow_redirects: bool = False) -> tuple[int, dict | str]:
    class NoRedirect(urllib.request.HTTPErrorProcessor):
        def http_response(self, request, response):
            return response
        https_response = http_response

    opener = urllib.request.build_opener() if follow_redirects \
        else urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(f"{BASE}{path}") as r:
            body = r.read()
            try:
                return r.status, json.loads(body)
            except Exception:
                return r.status, body.decode()
    except urllib.error.HTTPError as e:
        body = e.read()
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, body.decode()


def banner(title: str):
    print(f"\n{'─'*55}")
    print(f"  {title}")
    print(f"{'─'*55}")


# ─── 1. Shorten a URL ─────────────────────────────────────────────────────────

banner("1. Shorten a URL")
result = post("/shorten", {"url": "https://www.python.org/doc/"})
print(json.dumps(result, indent=2))
code = result["short_code"]

# ─── 2. Shorten the same URL again (de-dup) ───────────────────────────────────

banner("2. Submit same URL → same code returned (is_new=false)")
result2 = post("/shorten", {"url": "https://www.python.org/doc/"})
assert result2["short_code"] == code, "Expected the same code!"
print(f"  short_code : {result2['short_code']}  ✓ same as before")
print(f"  is_new     : {result2['is_new']}")

# ─── 3. Get info (0 clicks so far) ───────────────────────────────────────────

banner(f"3. GET /info/{code}  (before any clicks)")
status, info = get(f"/info/{code}")
print(f"  HTTP {status}")
print(json.dumps(info, indent=2))

# ─── 4. Redirect ─────────────────────────────────────────────────────────────

banner(f"4. GET /{code}  →  redirect")
status, body = get(f"/{code}")
print(f"  HTTP {status}  (302 expected)")

# ─── 5. Click count incremented ───────────────────────────────────────────────

banner(f"5. GET /info/{code}  (should show 1 click)")
_, info = get(f"/info/{code}")
print(f"  clicks: {info['clicks']}  ✓")

# ─── 6. Custom alias ─────────────────────────────────────────────────────────

banner("6. Custom alias  →  'pypi'")
alias_result = post("/shorten", {"url": "https://pypi.org", "custom_alias": "pypi"})
print(json.dumps(alias_result, indent=2))

# ─── 7. Custom alias conflict ────────────────────────────────────────────────

banner("7. Same alias, different URL  →  409 Conflict")
status, body = get("/shorten")   # just to show the path; real test below
try:
    post("/shorten", {"url": "https://github.com", "custom_alias": "pypi"})
except urllib.error.HTTPError as e:
    err = json.loads(e.read())
    print(f"  HTTP {e.code}  →  {err['detail']}")

# ─── 8. Link with expiry ──────────────────────────────────────────────────────

banner("8. Create a link expiring in 1 hour")
expiring = post("/shorten", {"url": "https://docs.fastapi.tiangolo.com", "expires_in_hours": 1})
print(f"  short_code : {expiring['short_code']}")
print(f"  expires_at : {expiring['expires_at']}")

# ─── 9. Unknown code ─────────────────────────────────────────────────────────

banner("9. Unknown code  →  404")
status, body = get("/nosuch")
print(f"  HTTP {status}  →  {body}")

# ─── CURL equivalents ─────────────────────────────────────────────────────────

print("\n" + "═"*55)
print("  cURL equivalents")
print("═"*55)
print("""
# Shorten a URL
curl -s -X POST http://localhost:8000/shorten \\
     -H 'Content-Type: application/json' \\
     -d '{"url":"https://example.com"}' | python -m json.tool

# Custom alias + expiry
curl -s -X POST http://localhost:8000/shorten \\
     -H 'Content-Type: application/json' \\
     -d '{"url":"https://example.com","custom_alias":"demo","expires_in_hours":24}' \\
     | python -m json.tool

# Redirect (follow with -L)
curl -L http://localhost:8000/<code>

# Info / stats
curl -s http://localhost:8000/info/<code> | python -m json.tool
""")