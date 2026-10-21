from .conftest import add_question, create_survey, register


def choice_question(title="选择", qtype="single_choice"):
    data = {
        "type": qtype,
        "title": title,
        "required": True,
        "options": [{"label": "A"}, {"label": "B"}],
        "jump_rules": [],
    }
    if qtype == "multiple_choice":
        data["validation"] = {"min_choices": 1, "max_choices": 2}
    return data


def test_create_and_list_survey(logged_in):
    survey = create_survey(logged_in)
    rows = logged_in.get("/api/surveys").get_json()["data"]
    assert survey["status"] == "draft"
    assert len(rows) == 1
    assert rows[0]["public_id"]


def test_only_creator_can_access_management(client):
    register(client, "Owner")
    survey = create_survey(client)
    client.post("/api/auth/logout", json={})
    register(client, "Other")
    assert client.get(f"/api/surveys/{survey['_id']}").status_code == 403


def test_draft_can_update(logged_in):
    survey = create_survey(logged_in)
    response = logged_in.put(
        f"/api/surveys/{survey['_id']}",
        json={"title": "新标题", "allow_anonymous": True},
    )
    assert response.status_code == 200
    assert response.get_json()["data"]["title"] == "新标题"


def test_all_four_question_types_can_be_added(logged_in):
    survey = create_survey(logged_in)
    questions = [
        choice_question(qtype="single_choice"),
        choice_question(qtype="multiple_choice"),
        {"type": "text", "title": "意见", "required": False, "validation": {"max_length": 20}},
        {"type": "number", "title": "年龄", "required": True, "validation": {"min": 0}, "jump_rules": []},
    ]
    created = [add_question(logged_in, survey["_id"], q) for q in questions]
    assert {q["type"] for q in created} == {"single_choice", "multiple_choice", "text", "number"}
    assert all(q["question_id"].startswith("q_") for q in created)
    assert created[0]["options"][0]["option_id"].startswith("opt_")


def test_question_update_delete_and_order(logged_in):
    survey = create_survey(logged_in)
    q1 = add_question(logged_in, survey["_id"], choice_question("一"))
    q2 = add_question(logged_in, survey["_id"], {"type": "text", "title": "二", "required": False})
    updated = logged_in.put(
        f"/api/surveys/{survey['_id']}/questions/{q2['question_id']}",
        json={"title": "二（修改）"},
    )
    assert updated.get_json()["data"]["title"] == "二（修改）"
    reordered = logged_in.put(
        f"/api/surveys/{survey['_id']}/questions/order",
        json={"question_ids": [q2["question_id"], q1["question_id"]]},
    )
    assert reordered.get_json()["data"][0]["question_id"] == q2["question_id"]
    assert logged_in.delete(f"/api/surveys/{survey['_id']}/questions/{q1['question_id']}").status_code == 200


def test_delete_referenced_question_is_rejected(logged_in):
    survey = create_survey(logged_in)
    q1 = add_question(logged_in, survey["_id"], choice_question("一"))
    q2 = add_question(logged_in, survey["_id"], {"type": "text", "title": "二", "required": False})
    q1["jump_rules"] = [{"operator": "equals", "value": q1["options"][0]["option_id"], "target_question_id": q2["question_id"]}]
    logged_in.put(f"/api/surveys/{survey['_id']}/questions/{q1['question_id']}", json=q1)
    response = logged_in.delete(f"/api/surveys/{survey['_id']}/questions/{q2['question_id']}")
    assert response.status_code == 409


def test_publish_close_and_freeze(logged_in):
    survey = create_survey(logged_in)
    add_question(logged_in, survey["_id"], choice_question())
    published = logged_in.post(f"/api/surveys/{survey['_id']}/publish", json={})
    assert published.status_code == 200
    assert published.get_json()["data"]["status"] == "published"
    assert logged_in.put(f"/api/surveys/{survey['_id']}", json={"title": "不能改"}).status_code == 409
    assert logged_in.post(f"/api/surveys/{survey['_id']}/questions", json=choice_question()).status_code == 409
    closed = logged_in.post(f"/api/surveys/{survey['_id']}/close", json={})
    assert closed.get_json()["data"]["status"] == "closed"
    assert logged_in.post(f"/api/surveys/{survey['_id']}/publish", json={}).status_code == 409

