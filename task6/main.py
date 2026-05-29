"""
FlexValidator — FastAPI application
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from models import ValidateRequest, ValidateResponse
from validator import validate

app = FastAPI(
    title="FlexValidator API",
    description=(
        "A flexible data-validation service. POST an object and a schema, "
        "get back `{valid, errors}`."
    ),
    version="1.0.0",
)


# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


# ── Core endpoint ─────────────────────────────────────────────────────────────

@app.post("/validate", response_model=ValidateResponse, tags=["validation"])
def validate_endpoint(body: ValidateRequest):
    """
    Validate *data* against *schema*.

    ### Supported types
    | type   | extra rules              |
    |--------|--------------------------|
    | string | `min`, `max` (length)    |
    | number | `min`, `max` (value)     |
    | email  | format check             |
    | url    | must start http/https    |
    | date   | ISO `YYYY-MM-DD` default |

    ### Custom messages
    Pass a `messages` object inside any field rule:
    ```json
    "age": {
      "type": "number",
      "min": 18,
      "messages": { "min": "You must be 18 or older." }
    }
    ```
    """
    # Convert Pydantic FieldRule objects → plain dicts for the validator core
    raw_schema = {
        field: rule.model_dump(exclude_none=True)
        for field, rule in body.schema_.items()
    }

    result = validate(body.data, raw_schema)
    return result


# ── Demo endpoint (shows example schema + data) ───────────────────────────────

@app.get("/example", tags=["meta"])
def example():
    """Returns a ready-to-copy example request body."""
    return JSONResponse(
        content={
            "schema": {
                "name":    {"type": "string",  "required": True,  "min": 2, "max": 50},
                "email":   {"type": "email",   "required": True},
                "age":     {"type": "number",  "required": True,  "min": 18, "max": 120},
                "website": {"type": "url",     "required": False},
                "dob":     {"type": "date",    "required": False},
            },
            "data": {
                "name":    "Alice",
                "email":   "alice@example.com",
                "age":     30,
                "website": "https://alice.dev",
                "dob":     "1994-06-15",
            },
        }
    )