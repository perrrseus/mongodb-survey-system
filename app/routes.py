import secrets
from datetime import timezone

import bcrypt
from bson import ObjectId
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from pymongo.errors import DuplicateKeyError

from .db import create_indexes, get_db
from .errors import BusinessError
from .services.jump_logic import validate_submission_path
from .services.publish_validation import validate_for_publish
from .utils import (
    current_user_id,
    json_result,
    login_required,
    parse_datetime,
    parse_object_id,
    utcnow,
)


api = Blueprint("api", __name__, url_prefix="/api")
pages = Blueprint("pages", __name__)


@api.app_errorhandler(BusinessError)
def handle_business_error(error):
    return jsonify(ok=False, error=error.message, errors=error.errors), error.status


@api.app_errorhandler(404)
def handle_404(_error):
    return jsonify(ok=False, error="接口不存在"), 404


def body():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise BusinessError("请求体必须是JSON对象")
    return payload


def owned_survey(survey_id):
    survey = get_db().surveys.find_one({"_id": parse_object_id(survey_id, "问卷")})
    if not survey:
        raise BusinessError("问卷不存在", 404)
    if survey["creator_id"] != current_user_id():
        raise BusinessError("无权访问该问卷", 403)
    return survey


def require_draft(survey):
    if survey["status"] != "draft":
        raise BusinessError("问卷发布后不能修改结构", 409)


def is_expired(survey):
    deadline = survey.get("deadline")
    if deadline is None:
        return False
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return utcnow() >= deadline


def public_survey_or_error(public_id):
    survey = get_db().surveys.find_one({"public_id": public_id})
    if not survey:
        raise BusinessError("问卷不存在", 404)
    if survey["status"] != "published":
        raise BusinessError("问卷当前不可填写", 409)
    if is_expired(survey):
        raise BusinessError("问卷已超过截止时间", 409)
    return survey


def new_id(prefix):
    return f"{prefix}_{secrets.token_urlsafe(9)}"


def normalize_question(payload, existing=None):
    if not isinstance(payload, dict):
        raise BusinessError("题目必须是对象")
    question = dict(existing or {})
    qtype = payload.get("type", question.get("type"))
    if qtype not in {"single_choice", "multiple_choice", "text", "number"}:
        raise BusinessError("题型不合法")
    question.update(
        {
            "question_id": question.get("question_id") or new_id("q"),
            "type": qtype,
            "title": payload.get("title", question.get("title", "")),
            "required": payload.get("required", question.get("required", False)),
        }
    )
    if not isinstance(question["title"], str) or not isinstance(question["required"], bool):
        raise BusinessError("题目title必须是字符串且required必须是Boolean")

    if qtype in {"single_choice", "multiple_choice"}:
        raw_options = payload.get("options", question.get("options", []))
        if not isinstance(raw_options, list):
            raise BusinessError("options必须是数组")
        options = []
        for option in raw_options:
            if not isinstance(option, dict) or not isinstance(option.get("label"), str):
                raise BusinessError("每个选项必须包含字符串label")
            options.append(
                {
                    "option_id": option.get("option_id") or new_id("opt"),
                    "label": option["label"],
                }
            )
        question["options"] = options
    else:
        question.pop("options", None)

    if qtype in {"multiple_choice", "text", "number"}:
        validation = payload.get("validation", question.get("validation", {}))
        if not isinstance(validation, dict):
            raise BusinessError("validation必须是对象")
        question["validation"] = validation
    else:
        question.pop("validation", None)

    if qtype in {"single_choice", "multiple_choice", "number"}:
        jump_rules = payload.get("jump_rules", question.get("jump_rules", []))
        if not isinstance(jump_rules, list) or any(not isinstance(rule, dict) for rule in jump_rules):
            raise BusinessError("jump_rules必须是对象数组")
        question["jump_rules"] = jump_rules
    else:
        question.pop("jump_rules", None)
    return question


@api.post("/auth/register")
def register():
    payload = body()
    username = payload.get("username")
    password = payload.get("password")
    if not isinstance(username, str) or not username.strip():
        raise BusinessError("username不能为空")
    if not isinstance(password, str) or len(password) < 6:
        raise BusinessError("密码至少6位")
    create_indexes(get_db())
    user = {
        "username": username,
        "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        "created_at": utcnow(),
    }
    try:
        result = get_db().users.insert_one(user)
    except DuplicateKeyError as exc:
        raise BusinessError("username已存在", 409) from exc
    session.clear()
    session["user_id"] = str(result.inserted_id)
    return json_result({"id": result.inserted_id, "username": username}, 201)


@api.post("/auth/login")
def login():
    payload = body()
    username = payload.get("username")
    password = payload.get("password")
    user = get_db().users.find_one({"username": username}) if isinstance(username, str) else None
    valid = (
        user
        and isinstance(password, str)
        and bcrypt.checkpw(password.encode(), user["password_hash"].encode())
    )
    if not valid:
        raise BusinessError("用户名或密码错误", 401)
    session.clear()
    session["user_id"] = str(user["_id"])
    return json_result({"id": user["_id"], "username": user["username"]})


@api.post("/auth/logout")
def logout():
    session.clear()
    return json_result(message="已退出登录")


@api.post("/surveys")
@login_required
def create_survey():
    payload = body()
    survey = {
        "creator_id": current_user_id(),
        "title": payload.get("title", ""),
        "description": payload.get("description", ""),
        "status": "draft",
        "allow_anonymous": payload.get("allow_anonymous", False),
        "allow_multiple_submissions": payload.get("allow_multiple_submissions", False),
        "deadline": parse_datetime(payload.get("deadline")),
        "public_id": secrets.token_urlsafe(12),
        "questions": [],
        "created_at": utcnow(),
        "published_at": None,
        "closed_at": None,
    }
    if not isinstance(survey["title"], str) or not isinstance(survey["description"], str):
        raise BusinessError("title和description必须是字符串")
    if not isinstance(survey["allow_anonymous"], bool) or not isinstance(
        survey["allow_multiple_submissions"], bool
    ):
        raise BusinessError("问卷开关必须是Boolean")
    create_indexes(get_db())
    survey["_id"] = get_db().surveys.insert_one(survey).inserted_id
    return json_result(survey, 201)


@api.get("/surveys")
@login_required
def list_surveys():
    surveys = list(get_db().surveys.find({"creator_id": current_user_id()}).sort("created_at", -1))
    return json_result(surveys)


@api.get("/surveys/<survey_id>")
@login_required
def get_survey(survey_id):
    return json_result(owned_survey(survey_id))


@api.put("/surveys/<survey_id>")
@login_required
def update_survey(survey_id):
    survey = owned_survey(survey_id)
    require_draft(survey)
    payload = body()
    if "status" in payload or "questions" in payload:
        raise BusinessError("status和questions不能通过普通PUT修改")
    allowed = {
        "title",
        "description",
        "allow_anonymous",
        "allow_multiple_submissions",
        "deadline",
    }
    update = {key: payload[key] for key in allowed if key in payload}
    if "deadline" in update:
        update["deadline"] = parse_datetime(update["deadline"])
    if "title" in update and not isinstance(update["title"], str):
        raise BusinessError("title必须是字符串")
    if "description" in update and not isinstance(update["description"], str):
        raise BusinessError("description必须是字符串")
    for key in ("allow_anonymous", "allow_multiple_submissions"):
        if key in update and not isinstance(update[key], bool):
            raise BusinessError(f"{key}必须是Boolean")
    get_db().surveys.update_one({"_id": survey["_id"]}, {"$set": update})
    return json_result(get_db().surveys.find_one({"_id": survey["_id"]}))


@api.post("/surveys/<survey_id>/publish")
@login_required
def publish_survey(survey_id):
    survey = owned_survey(survey_id)
    if survey["status"] != "draft":
        raise BusinessError("只有draft问卷可以发布", 409)
    errors = validate_for_publish(survey)
    if errors:
        raise BusinessError("发布校验失败", 400, errors)
    now = utcnow()
    get_db().surveys.update_one(
        {"_id": survey["_id"]}, {"$set": {"status": "published", "published_at": now}}
    )
    return json_result(get_db().surveys.find_one({"_id": survey["_id"]}))


@api.post("/surveys/<survey_id>/close")
@login_required
def close_survey(survey_id):
    survey = owned_survey(survey_id)
    if survey["status"] != "published":
        raise BusinessError("只有published问卷可以关闭", 409)
    get_db().surveys.update_one(
        {"_id": survey["_id"]}, {"$set": {"status": "closed", "closed_at": utcnow()}}
    )
    return json_result(get_db().surveys.find_one({"_id": survey["_id"]}))


@api.post("/surveys/<survey_id>/questions")
@login_required
def add_question(survey_id):
    survey = owned_survey(survey_id)
    require_draft(survey)
    question = normalize_question(body())
    get_db().surveys.update_one({"_id": survey["_id"]}, {"$push": {"questions": question}})
    return json_result(question, 201)


@api.put("/surveys/<survey_id>/questions/<qid>")
@login_required
def update_question(survey_id, qid):
    survey = owned_survey(survey_id)
    require_draft(survey)
    existing = next((q for q in survey["questions"] if q["question_id"] == qid), None)
    if not existing:
        raise BusinessError("题目不存在", 404)
    question = normalize_question(body(), existing)
    get_db().surveys.update_one(
        {"_id": survey["_id"], "questions.question_id": qid},
        {"$set": {"questions.$": question}},
    )
    return json_result(question)


@api.delete("/surveys/<survey_id>/questions/<qid>")
@login_required
def delete_question(survey_id, qid):
    survey = owned_survey(survey_id)
    require_draft(survey)
    if not any(q["question_id"] == qid for q in survey["questions"]):
        raise BusinessError("题目不存在", 404)
    references = [
        q["question_id"]
        for q in survey["questions"]
        if any(rule.get("target_question_id") == qid for rule in q.get("jump_rules", []))
    ]
    if references:
        raise BusinessError("该题目仍被跳转规则引用，请先删除对应规则", 409)
    get_db().surveys.update_one({"_id": survey["_id"]}, {"$pull": {"questions": {"question_id": qid}}})
    return json_result(message="题目已删除")


@api.put("/surveys/<survey_id>/questions/order")
@login_required
def reorder_questions(survey_id):
    survey = owned_survey(survey_id)
    require_draft(survey)
    order = body().get("question_ids")
    current = {q["question_id"]: q for q in survey["questions"]}
    if not isinstance(order, list) or len(order) != len(set(order)) or set(order) != set(current):
        raise BusinessError("question_ids必须完整且不重复")
    questions = [current[qid] for qid in order]
    get_db().surveys.update_one({"_id": survey["_id"]}, {"$set": {"questions": questions}})
    return json_result(questions)


@api.get("/public/surveys/<public_id>")
@login_required
def get_public_survey(public_id):
    survey = public_survey_or_error(public_id)
    allowed = {
        "title": survey["title"],
        "description": survey["description"],
        "public_id": survey["public_id"],
        "deadline": survey.get("deadline"),
        "questions": survey["questions"],
    }
    return json_result(allowed)


@api.post("/public/surveys/<public_id>/responses")
@login_required
def submit_response(public_id):
    survey = public_survey_or_error(public_id)
    respondent_id = current_user_id()
    if not survey["allow_multiple_submissions"] and get_db().responses.find_one(
        {"survey_id": survey["_id"], "respondent_id": respondent_id}
    ):
        raise BusinessError("该问卷不允许重复提交", 409)
    answers = body().get("answers")
    if not isinstance(answers, list):
        raise BusinessError("answers必须是数组")
    normalized = validate_submission_path(survey["questions"], answers)
    response = {
        "survey_id": survey["_id"],
        "respondent_id": respondent_id,
        "answers": normalized,
        "submitted_at": utcnow(),
    }
    response["_id"] = get_db().responses.insert_one(response).inserted_id
    return json_result({"id": response["_id"], "submitted_at": response["submitted_at"]}, 201)


def question_statistics(survey, question):
    qid = question["question_id"]
    base = [
        {"$match": {"survey_id": survey["_id"]}},
        {"$unwind": "$answers"},
        {"$match": {"answers.question_id": qid}},
    ]
    qtype = question["type"]
    if qtype == "single_choice":
        pipeline = base + [{"$group": {"_id": "$answers.value", "count": {"$sum": 1}}}]
        rows = list(get_db().responses.aggregate(pipeline))
        counts = {row["_id"]: row["count"] for row in rows}
        return {
            "question_id": qid,
            "type": qtype,
            "counts": {option["option_id"]: counts.get(option["option_id"], 0) for option in question["options"]},
            "total_answers": sum(row["count"] for row in rows),
        }
    if qtype == "multiple_choice":
        pipeline = base + [
            {"$unwind": "$answers.value"},
            {"$group": {"_id": "$answers.value", "count": {"$sum": 1}}},
        ]
        counts = {row["_id"]: row["count"] for row in get_db().responses.aggregate(pipeline)}
        return {
            "question_id": qid,
            "type": qtype,
            "counts": {option["option_id"]: counts.get(option["option_id"], 0) for option in question["options"]},
        }
    values = [row["value"] for row in get_db().responses.aggregate(base + [{"$project": {"_id": 0, "value": "$answers.value"}}])]
    result = {"question_id": qid, "type": qtype, "values": values}
    if qtype == "number":
        result["average"] = (sum(values) / len(values)) if values else None
    return result


@api.get("/surveys/<survey_id>/statistics")
@login_required
def all_statistics(survey_id):
    survey = owned_survey(survey_id)
    return json_result(
        {
            "survey_id": survey["_id"],
            "total_responses": get_db().responses.count_documents({"survey_id": survey["_id"]}),
            "questions": [question_statistics(survey, question) for question in survey["questions"]],
        }
    )


@api.get("/surveys/<survey_id>/questions/<qid>/statistics")
@login_required
def single_statistics(survey_id, qid):
    survey = owned_survey(survey_id)
    question = next((q for q in survey["questions"] if q["question_id"] == qid), None)
    if not question:
        raise BusinessError("题目不存在", 404)
    return json_result(question_statistics(survey, question))


@pages.get("/")
def home():
    return redirect(url_for("pages.dashboard") if session.get("user_id") else url_for("pages.auth_page"))


@pages.get("/auth")
def auth_page():
    return render_template("auth.html")


@pages.get("/surveys")
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("pages.auth_page"))
    return render_template("dashboard.html")


@pages.get("/surveys/<survey_id>/edit")
def editor(survey_id):
    if not session.get("user_id"):
        return redirect(url_for("pages.auth_page"))
    return render_template("editor.html", survey_id=survey_id)


@pages.get("/survey/<public_id>")
def fill_survey(public_id):
    if not session.get("user_id"):
        return redirect(url_for("pages.auth_page"))
    return render_template("fill.html", public_id=public_id)


@pages.get("/surveys/<survey_id>/statistics")
def statistics_page(survey_id):
    if not session.get("user_id"):
        return redirect(url_for("pages.auth_page"))
    return render_template("statistics.html", survey_id=survey_id)

