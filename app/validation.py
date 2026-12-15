"""Manual validation so every failure maps to the same structured error.

Each validator returns a list of {field, message}; an empty list means valid.
"""
import re
from datetime import date, datetime

from .models import CATEGORIES, ITEM_STATUSES, TYPES

EDITABLE_FIELDS = ["type", "title", "description", "category", "locationId", "locationDetail", "date",
                   "status", "secretDetail", "verificationPrompt"]
READ_ONLY_FIELDS = ["id", "owner", "ownerId", "createdAt", "updatedAt", "resolvedAt", "photoUrl", "location"]

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def parse_date(value):
    if not isinstance(value, str) or not _DATE.match(value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _one_of(allowed):
    return ", ".join(allowed)


def _str_len(body, field, low, high, required, label):
    value = body.get(field)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not low <= len(value.strip()) <= high:
        need = "is required and must" if required else "must"
        return {"field": field, "message": f"{label} {need} be a string of {low} to {high} characters."}
    return None


def _unknown_fields(body, allowed, read_only=()):
    errors = []
    for key in body:
        if key in read_only:
            errors.append({"field": key, "message": "This field is read-only and cannot be set."})
        elif key not in allowed:
            errors.append({"field": key, "message": f"Unknown field. Allowed fields: {_one_of(allowed)}."})
    return errors


def _require_object(body):
    if not isinstance(body, dict):
        return [{"field": "body", "message": "Request body must be a JSON object."}]
    return None


# ---------- Auth ----------
def validate_register(body):
    if (err := _require_object(body)) is not None:
        return err
    errors = _unknown_fields(body, ["email", "password", "name"])
    email = body.get("email")
    if not isinstance(email, str) or len(email) > 254 or not _EMAIL.match(email.strip()):
        errors.append({"field": "email", "message": "A valid email address is required."})
    password = body.get("password")
    if (not isinstance(password, str) or not 8 <= len(password) <= 128
            or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password)):
        errors.append({"field": "password",
                       "message": "Password must be 8 to 128 characters and contain a letter and a digit."})
    if (e := _str_len(body, "name", 2, 80, True, "Name")):
        errors.append(e)
    return errors


def validate_login(body):
    if (err := _require_object(body)) is not None:
        return err
    errors = []
    for field in ("email", "password"):
        if not isinstance(body.get(field), str) or not body[field].strip():
            errors.append({"field": field, "message": f"{field.capitalize()} is required."})
    return errors


# ---------- Items ----------
def validate_item_body(body):
    """Validate a POST/PUT body. PUT replaces the editable fields, so both share the rules."""
    if (err := _require_object(body)) is not None:
        return err
    errors = _unknown_fields(body, EDITABLE_FIELDS, READ_ONLY_FIELDS)

    item_type = body.get("type")
    if item_type not in TYPES:
        errors.append({"field": "type", "message": f"Type is required and must be one of: {_one_of(TYPES)}."})

    for field, low, high, required, label in (
        ("title", 3, 100, True, "Title"),
        ("locationDetail", 0, 120, False, "Location detail"),
    ):
        if (e := _str_len(body, field, low, high, required, label)):
            errors.append(e)

    description = body.get("description")
    if description is not None and (not isinstance(description, str) or len(description) > 1000):
        errors.append({"field": "description", "message": "Description must be a string of at most 1000 characters."})

    if body.get("category") not in CATEGORIES:
        errors.append({"field": "category", "message": f"Category is required and must be one of: {_one_of(CATEGORIES)}."})

    location_id = body.get("locationId")
    if not isinstance(location_id, int) or isinstance(location_id, bool) or location_id < 1:
        errors.append({"field": "locationId", "message": "locationId is required and must be a positive integer."})

    parsed = parse_date(body.get("date"))
    if parsed is None:
        errors.append({"field": "date", "message": "Date is required and must be a valid date in YYYY-MM-DD format."})
    elif parsed > date.today():
        errors.append({"field": "date", "message": "Date cannot be in the future."})

    status = body.get("status")
    if status is not None and status not in ITEM_STATUSES:
        errors.append({"field": "status", "message": f"Status must be one of: {_one_of(ITEM_STATUSES)}."})

    for field, high, label in (("secretDetail", 200, "Secret detail"), ("verificationPrompt", 200, "Verification prompt")):
        value = body.get(field)
        if value is None:
            continue
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= high:
            errors.append({"field": field, "message": f"{label} must be a string of 1 to {high} characters."})
        elif item_type == "lost":
            errors.append({"field": field, "message": f"{label} can only be set on found items."})

    if body.get("verificationPrompt") and not body.get("secretDetail"):
        errors.append({"field": "verificationPrompt", "message": "A verification prompt needs a secret detail."})

    return errors


def validate_list_query(params):
    """Validate GET /items query parameters. Returns (errors, filters)."""
    errors, filters = [], {"page": 1, "perPage": 12}

    for name, low, high in (("page", 1, 100000), ("perPage", 1, 100), ("locationId", 1, 10**9), ("ownerId", 1, 10**9)):
        raw = params.get(name)
        if raw is None or raw == "":
            continue
        if raw.isdigit() and low <= int(raw) <= high:
            filters[name] = int(raw)
        else:
            errors.append({"field": name, "message": f"{name} must be an integer between {low} and {high}."})

    for name, allowed in (("type", TYPES), ("category", CATEGORIES), ("status", ITEM_STATUSES)):
        raw = params.get(name)
        if raw is None or raw == "":
            continue
        if raw in allowed:
            filters[name] = raw
        else:
            errors.append({"field": name, "message": f"{name} must be one of: {_one_of(allowed)}."})

    for name in ("dateFrom", "dateTo"):
        raw = params.get(name)
        if raw is None or raw == "":
            continue
        parsed = parse_date(raw)
        if parsed is None:
            errors.append({"field": name, "message": f"{name} must be a valid date in YYYY-MM-DD format."})
        else:
            filters[name] = parsed
    if "dateFrom" in filters and "dateTo" in filters and filters["dateFrom"] > filters["dateTo"]:
        errors.append({"field": "dateFrom", "message": "dateFrom must be on or before dateTo."})

    raw = params.get("mine")
    if raw is not None and raw != "":
        if raw in ("true", "false"):
            filters["mine"] = raw == "true"
        else:
            errors.append({"field": "mine", "message": "mine must be true or false."})

    search = params.get("search")
    if search:
        if len(search) > 100:
            errors.append({"field": "search", "message": "search must be at most 100 characters."})
        else:
            filters["search"] = search.strip()

    return errors, filters


# ---------- Claims ----------
def validate_claim_body(body, needs_answer):
    if (err := _require_object(body)) is not None:
        return err
    errors = _unknown_fields(body, ["message", "verificationAnswer"])
    if (e := _str_len(body, "message", 10, 1000, True, "Message")):
        errors.append(e)
    answer = body.get("verificationAnswer")
    if needs_answer:
        if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 300:
            errors.append({"field": "verificationAnswer",
                           "message": "The finder asks a verification question. Answer it in 1 to 300 characters."})
    elif answer is not None and (not isinstance(answer, str) or len(answer) > 300):
        errors.append({"field": "verificationAnswer", "message": "verificationAnswer must be at most 300 characters."})
    return errors


def validate_claim_decision(body):
    if (err := _require_object(body)) is not None:
        return err
    errors = _unknown_fields(body, ["status"])
    if body.get("status") not in ("approved", "rejected", "withdrawn"):
        errors.append({"field": "status", "message": "status is required and must be one of: approved, rejected, withdrawn."})
    return errors


# ---------- AI ----------
def validate_cleanup_body(body):
    if (err := _require_object(body)) is not None:
        return err
    errors = _unknown_fields(body, ["text", "type"])
    if (e := _str_len(body, "text", 5, 1000, True, "Text")):
        errors.append(e)
    if body.get("type") is not None and body.get("type") not in TYPES:
        errors.append({"field": "type", "message": f"type must be one of: {_one_of(TYPES)}."})
    return errors
