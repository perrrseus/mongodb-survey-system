from numbers import Real


QUESTION_TYPES = {"single_choice", "multiple_choice", "text", "number"}
OPERATORS = {
    "single_choice": {"equals"},
    "multiple_choice": {"contains_any", "contains_all", "equals"},
    "number": {"equals", "lt", "lte", "gt", "gte"},
    "text": set(),
}


def validate_for_publish(survey):
    errors = []
    if not isinstance(survey.get("title"), str) or not survey["title"].strip():
        errors.append("问卷标题不能为空")
    questions = survey.get("questions")
    if not isinstance(questions, list) or not questions:
        errors.append("至少需要一道题目")
        return errors

    question_ids = [question.get("question_id") for question in questions]
    if any(not isinstance(qid, str) or not qid for qid in question_ids):
        errors.append("每道题必须有有效question_id")
    if len(question_ids) != len(set(question_ids)):
        errors.append("question_id必须唯一")
    positions = {qid: index for index, qid in enumerate(question_ids)}

    for index, question in enumerate(questions):
        prefix = f"第{index + 1}题"
        qtype = question.get("type")
        if qtype not in QUESTION_TYPES:
            errors.append(f"{prefix}题型不合法")
            continue
        if not isinstance(question.get("title"), str) or not question["title"].strip():
            errors.append(f"{prefix}标题不能为空")
        if not isinstance(question.get("required"), bool):
            errors.append(f"{prefix} required必须是Boolean")

        options = question.get("options", [])
        option_ids = []
        if qtype in {"single_choice", "multiple_choice"}:
            if not isinstance(options, list) or len(options) < 2:
                errors.append(f"{prefix}至少需要两个选项")
                if not isinstance(options, list):
                    options = []
            for option in options:
                option_ids.append(option.get("option_id"))
                if not isinstance(option.get("option_id"), str) or not option["option_id"]:
                    errors.append(f"{prefix}存在无效option_id")
                if not isinstance(option.get("label"), str) or not option["label"].strip():
                    errors.append(f"{prefix}存在空选项标签")
            if len(option_ids) != len(set(option_ids)):
                errors.append(f"{prefix} option_id必须唯一")

        validation = question.get("validation") or {}
        if not isinstance(validation, dict):
            errors.append(f"{prefix} validation必须是对象")
            validation = {}
        if qtype == "multiple_choice":
            minimum = validation.get("min_choices")
            maximum = validation.get("max_choices")
            if minimum is not None and (not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 0):
                errors.append(f"{prefix} min_choices不合法")
            if maximum is not None and (not isinstance(maximum, int) or isinstance(maximum, bool) or maximum < 0):
                errors.append(f"{prefix} max_choices不合法")
            if isinstance(minimum, int) and isinstance(maximum, int) and minimum > maximum:
                errors.append(f"{prefix} min_choices不能大于max_choices")
            if isinstance(maximum, int) and maximum > len(options):
                errors.append(f"{prefix} max_choices不能大于选项数")
        elif qtype == "text":
            minimum = validation.get("min_length")
            maximum = validation.get("max_length")
            if minimum is not None and (not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 0):
                errors.append(f"{prefix} min_length不合法")
            if maximum is not None and (not isinstance(maximum, int) or isinstance(maximum, bool) or maximum < 0):
                errors.append(f"{prefix} max_length不合法")
            if isinstance(minimum, int) and isinstance(maximum, int) and minimum > maximum:
                errors.append(f"{prefix} min_length不能大于max_length")
        elif qtype == "number":
            minimum = validation.get("min")
            maximum = validation.get("max")
            if minimum is not None and (not isinstance(minimum, Real) or isinstance(minimum, bool)):
                errors.append(f"{prefix} min必须是数字")
            if maximum is not None and (not isinstance(maximum, Real) or isinstance(maximum, bool)):
                errors.append(f"{prefix} max必须是数字")
            if isinstance(minimum, Real) and isinstance(maximum, Real) and minimum > maximum:
                errors.append(f"{prefix} min不能大于max")
            if "integer_only" in validation and not isinstance(validation["integer_only"], bool):
                errors.append(f"{prefix} integer_only必须是Boolean")

        for rule in question.get("jump_rules") or []:
            operator = rule.get("operator")
            target = rule.get("target_question_id")
            if operator not in OPERATORS[qtype]:
                errors.append(f"{prefix}跳转operator不合法")
            if target not in positions:
                errors.append(f"{prefix}跳转目标不存在")
            elif positions[target] <= index:
                errors.append(f"{prefix}只允许向后跳转")
            value = rule.get("value")
            option_set = set(option_ids)
            if qtype == "single_choice" and value not in option_set:
                errors.append(f"{prefix}跳转值不是有效option_id")
            if qtype == "multiple_choice":
                if not isinstance(value, list) or not set(value).issubset(option_set):
                    errors.append(f"{prefix}跳转值必须是有效option_id数组")
            if qtype == "number" and (not isinstance(value, Real) or isinstance(value, bool)):
                errors.append(f"{prefix}跳转值必须是数字")

    return errors

