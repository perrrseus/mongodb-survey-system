from numbers import Real

from app.errors import BusinessError


def _is_number(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def validate_answer(question, value):
    qtype = question.get("type")
    validation = question.get("validation") or {}
    options = question.get("options") or []
    option_ids = {option.get("option_id") for option in options}

    if qtype == "single_choice":
        if not isinstance(value, str) or value not in option_ids:
            raise BusinessError(f"题目“{question.get('title', '')}”包含无效单选答案")
    elif qtype == "multiple_choice":
        if not isinstance(value, list):
            raise BusinessError(f"题目“{question.get('title', '')}”的答案必须是数组")
        if any(not isinstance(item, str) for item in value):
            raise BusinessError("多选答案必须由option_id字符串组成")
        if len(value) != len(set(value)):
            raise BusinessError("多选答案不允许重复option_id")
        if not set(value).issubset(option_ids):
            raise BusinessError("多选答案包含不存在的option_id")
        minimum = validation.get("min_choices")
        maximum = validation.get("max_choices")
        if minimum is not None and len(value) < minimum:
            raise BusinessError(f"至少选择{minimum}项")
        if maximum is not None and len(value) > maximum:
            raise BusinessError(f"最多选择{maximum}项")
    elif qtype == "text":
        if not isinstance(value, str):
            raise BusinessError("文本题答案必须是字符串")
        minimum = validation.get("min_length")
        maximum = validation.get("max_length")
        if minimum is not None and len(value) < minimum:
            raise BusinessError(f"文本长度不能少于{minimum}")
        if maximum is not None and len(value) > maximum:
            raise BusinessError(f"文本长度不能超过{maximum}")
    elif qtype == "number":
        if not _is_number(value):
            raise BusinessError("数字题答案必须是数字")
        minimum = validation.get("min")
        maximum = validation.get("max")
        if minimum is not None and value < minimum:
            raise BusinessError(f"数字不能小于{minimum}")
        if maximum is not None and value > maximum:
            raise BusinessError(f"数字不能大于{maximum}")
        if validation.get("integer_only") and not float(value).is_integer():
            raise BusinessError("数字必须是整数")
    else:
        raise BusinessError("未知题型")

    return value

