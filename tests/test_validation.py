import pytest

from app.errors import BusinessError
from app.services.publish_validation import validate_for_publish
from app.services.validation import validate_answer


def survey_with(questions):
    return {"title": "问卷", "questions": questions}


def valid_choice(qid="q1"):
    return {"question_id": qid, "type": "single_choice", "title": "单选", "required": True, "options": [{"option_id": "a", "label": "A"}, {"option_id": "b", "label": "B"}], "jump_rules": []}


def test_publish_rejects_no_questions():
    assert "至少需要一道题目" in validate_for_publish(survey_with([]))


def test_publish_rejects_invalid_options():
    q = valid_choice(); q["options"] = [{"option_id": "a", "label": ""}]
    errors = validate_for_publish(survey_with([q]))
    assert any("至少需要两个选项" in e for e in errors)
    assert any("空选项" in e for e in errors)


def test_publish_rejects_invalid_validation():
    q = {"question_id": "q1", "type": "number", "title": "数值", "required": True, "validation": {"min": 10, "max": 1}, "jump_rules": []}
    assert any("min不能大于max" in e for e in validate_for_publish(survey_with([q])))


def test_publish_rejects_missing_and_backward_jump_targets():
    q1 = valid_choice("q1")
    q2 = valid_choice("q2")
    q1["jump_rules"] = [{"operator": "equals", "value": "a", "target_question_id": "missing"}]
    assert any("目标不存在" in e for e in validate_for_publish(survey_with([q1, q2])))
    q2["jump_rules"] = [{"operator": "equals", "value": "a", "target_question_id": "q1"}]
    assert any("向后跳转" in e for e in validate_for_publish(survey_with([q1, q2])))


@pytest.mark.parametrize(
    "question,value",
    [
        (valid_choice(), "missing"),
        ({"type": "multiple_choice", "title": "多选", "options": [{"option_id": "a"}], "validation": {"min_choices": 2}}, ["a"]),
        ({"type": "multiple_choice", "title": "多选", "options": [{"option_id": "a"}], "validation": {}}, ["a", "a"]),
        ({"type": "text", "title": "文本", "validation": {"min_length": 3}}, "ab"),
        ({"type": "number", "title": "数字", "validation": {"min": 1, "max": 5}}, 7),
        ({"type": "number", "title": "数字", "validation": {"integer_only": True}}, 1.5),
    ],
)
def test_answer_validation_rejects_invalid_values(question, value):
    with pytest.raises(BusinessError):
        validate_answer(question, value)


def test_answer_validation_accepts_valid_values():
    validate_answer(valid_choice(), "a")
    validate_answer({"type": "text", "title": "文本", "validation": {"max_length": 5}}, "ok")
    validate_answer({"type": "number", "title": "数字", "validation": {"integer_only": True}}, 2)

