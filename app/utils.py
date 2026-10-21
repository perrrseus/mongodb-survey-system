from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from flask import jsonify, session

from .errors import BusinessError


def utcnow():
    return datetime.now(timezone.utc)


def parse_object_id(value, label="资源"):
    try:
        return ObjectId(value)
    except Exception as exc:
        raise BusinessError(f"{label}ID无效", 404) from exc


def parse_datetime(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise BusinessError("deadline必须是ISO 8601日期时间") from exc


def json_safe(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    return value


def json_result(data=None, status=200, **extra):
    payload = {"ok": status < 400}
    if data is not None:
        payload["data"] = json_safe(data)
    payload.update(extra)
    return jsonify(payload), status


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            raise BusinessError("请先登录", 401)
        return func(*args, **kwargs)

    return wrapper


def current_user_id():
    return ObjectId(session["user_id"])

