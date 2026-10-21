from datetime import datetime, timedelta, timezone

from .conftest import add_question, create_survey, register


def build_published(client, multiple=False, deadline=None):
    survey = create_survey(client, allow_multiple_submissions=multiple, deadline=deadline)
    q1 = add_question(client, survey["_id"], {"type": "single_choice", "title": "选择", "required": True, "options": [{"label": "A"}, {"label": "B"}], "jump_rules": []})
    q2 = add_question(client, survey["_id"], {"type": "number", "title": "分数", "required": True, "validation": {"min": 0, "max": 10}, "jump_rules": []})
    response = client.post(f"/api/surveys/{survey['_id']}/publish", json={})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["data"], q1, q2


def switch_user(client, username="Respondent"):
    client.post("/api/auth/logout", json={})
    assert register(client, username).status_code == 201


def answers(q1, q2, score=8):
    return {"answers": [{"question_id": q1["question_id"], "value": q1["options"][0]["option_id"]}, {"question_id": q2["question_id"], "value": score}]}


def test_public_get_returns_only_filling_fields(logged_in):
    survey, _, _ = build_published(logged_in)
    result = logged_in.get(f"/api/public/surveys/{survey['public_id']}").get_json()["data"]
    assert "creator_id" not in result
    assert "_id" not in result
    assert set(result) == {"title", "description", "public_id", "deadline", "questions"}


def test_normal_submission_and_numeric_type(logged_in, db):
    survey, q1, q2 = build_published(logged_in)
    switch_user(logged_in)
    response = logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2, 8))
    assert response.status_code == 201
    stored = db.responses.find_one({})
    assert stored["answers"][1]["value"] == 8
    assert isinstance(stored["answers"][1]["value"], int)


def test_second_submission_rejected_by_default(logged_in):
    survey, q1, q2 = build_published(logged_in)
    switch_user(logged_in)
    first = logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2))
    second = logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2))
    assert first.status_code == 201
    assert second.status_code == 409


def test_multiple_submissions_allowed(logged_in):
    survey, q1, q2 = build_published(logged_in, multiple=True)
    switch_user(logged_in)
    assert logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2)).status_code == 201
    assert logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2, 9)).status_code == 201


def test_deadline_after_expiry_rejected(logged_in):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    survey, q1, q2 = build_published(logged_in, deadline=past)
    switch_user(logged_in)
    assert logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2)).status_code == 409


def test_closed_survey_rejected(logged_in):
    survey, q1, q2 = build_published(logged_in)
    logged_in.post(f"/api/surveys/{survey['_id']}/close", json={})
    switch_user(logged_in)
    assert logged_in.post(f"/api/public/surveys/{survey['public_id']}/responses", json=answers(q1, q2)).status_code == 409


def test_statistics_for_all_types_and_skipped_answer(logged_in, db):
    owner_id = db.users.find_one({"username": "Alice"})["_id"]
    survey = create_survey(logged_in, allow_multiple_submissions=True)
    sid = survey["_id"]
    q_single = add_question(logged_in, sid, {"type": "single_choice", "title": "单选", "required": True, "options": [{"label": "A"}, {"label": "B"}], "jump_rules": []})
    q_multi = add_question(logged_in, sid, {"type": "multiple_choice", "title": "多选", "required": False, "options": [{"label": "X"}, {"label": "Y"}], "validation": {"min_choices": 1}, "jump_rules": []})
    q_text = add_question(logged_in, sid, {"type": "text", "title": "文本", "required": False, "validation": {}})
    q_num = add_question(logged_in, sid, {"type": "number", "title": "数字", "required": False, "validation": {}, "jump_rules": []})
    published = logged_in.post(f"/api/surveys/{sid}/publish", json={}).get_json()["data"]
    from bson import ObjectId
    survey_oid = ObjectId(sid)
    x, y = q_multi["options"][0]["option_id"], q_multi["options"][1]["option_id"]
    a, b = q_single["options"][0]["option_id"], q_single["options"][1]["option_id"]
    db.responses.insert_many([
        {"survey_id": survey_oid, "respondent_id": owner_id, "answers": [{"question_id": q_single["question_id"], "value": a}, {"question_id": q_multi["question_id"], "value": [x, y]}, {"question_id": q_text["question_id"], "value": "好"}, {"question_id": q_num["question_id"], "value": 2}], "submitted_at": datetime.now(timezone.utc)},
        {"survey_id": survey_oid, "respondent_id": ObjectId(), "answers": [{"question_id": q_single["question_id"], "value": b}, {"question_id": q_multi["question_id"], "value": [x]}, {"question_id": q_num["question_id"], "value": 4}], "submitted_at": datetime.now(timezone.utc)},
    ])
    result = logged_in.get(f"/api/surveys/{sid}/statistics").get_json()["data"]
    stats = {item["question_id"]: item for item in result["questions"]}
    assert stats[q_single["question_id"]]["counts"] == {a: 1, b: 1}
    assert stats[q_single["question_id"]]["total_answers"] == 2
    assert stats[q_multi["question_id"]]["counts"] == {x: 2, y: 1}
    assert stats[q_text["question_id"]]["values"] == ["好"]
    assert stats[q_num["question_id"]]["average"] == 3


def test_statistics_only_creator(logged_in):
    survey, _, _ = build_published(logged_in)
    switch_user(logged_in)
    assert logged_in.get(f"/api/surveys/{survey['_id']}/statistics").status_code == 403

