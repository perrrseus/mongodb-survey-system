import pytest

from app.errors import BusinessError
from app.services.jump_logic import rule_matches, validate_submission_path


def questions_for_jump(rule):
    return [
        {"question_id": "q1", "type": "single_choice", "title": "入口", "required": True, "options": [{"option_id": "a"}, {"option_id": "b"}], "jump_rules": [rule]},
        {"question_id": "q2", "type": "text", "title": "被跳过", "required": True, "validation": {}},
        {"question_id": "q3", "type": "number", "title": "终点", "required": True, "validation": {"integer_only": True}, "jump_rules": []},
    ]


def test_single_choice_jump_skips_required_question():
    questions = questions_for_jump({"operator": "equals", "value": "a", "target_question_id": "q3"})
    result = validate_submission_path(questions, [{"question_id": "q1", "value": "a"}, {"question_id": "q3", "value": 2}])
    assert [answer["question_id"] for answer in result] == ["q1", "q3"]


def test_illegal_submitted_path_is_rejected():
    questions = questions_for_jump({"operator": "equals", "value": "a", "target_question_id": "q3"})
    with pytest.raises(BusinessError, match="被跳过"):
        validate_submission_path(questions, [{"question_id": "q1", "value": "a"}, {"question_id": "q2", "value": "夹带"}, {"question_id": "q3", "value": 2}])


def test_required_on_actual_path_is_enforced():
    questions = questions_for_jump({"operator": "equals", "value": "a", "target_question_id": "q3"})
    with pytest.raises(BusinessError, match="必答题"):
        validate_submission_path(questions, [{"question_id": "q1", "value": "b"}, {"question_id": "q3", "value": 2}])


@pytest.mark.parametrize(
    "operator,value,expected,matched",
    [
        ("contains_any", ["a", "c"], ["b", "c"], True),
        ("contains_all", ["a", "b", "c"], ["a", "c"], True),
        ("contains_all", ["a"], ["a", "b"], False),
        ("equals", ["b", "a"], ["a", "b"], True),
        ("equals", ["a", "b"], ["a"], False),
    ],
)
def test_multiple_choice_jump_operators(operator, value, expected, matched):
    assert rule_matches("multiple_choice", value, {"operator": operator, "value": expected}) is matched


@pytest.mark.parametrize(
    "operator,value,expected,matched",
    [("equals", 5, 5, True), ("lt", 4, 5, True), ("lte", 5, 5, True), ("gt", 6, 5, True), ("gte", 5, 5, True)],
)
def test_number_jump_operators(operator, value, expected, matched):
    assert rule_matches("number", value, {"operator": operator, "value": expected}) is matched


def test_first_matching_rule_wins():
    questions = questions_for_jump({"operator": "equals", "value": "a", "target_question_id": "q3"})
    questions[0]["jump_rules"].append({"operator": "equals", "value": "a", "target_question_id": "q2"})
    result = validate_submission_path(questions, [{"question_id": "q1", "value": "a"}, {"question_id": "q3", "value": 1}])
    assert [answer["question_id"] for answer in result] == ["q1", "q3"]

