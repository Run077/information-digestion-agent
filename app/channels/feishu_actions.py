from app.channels.base import IncomingAction

UNSUPPORTED_ACTION_REPLY = "这个操作暂时还不支持。"

ACTION_TO_TEXT = {
    "start_learning": "开始学习",
    "开始学习": "开始学习",
    "quick_awareness_digest": "快速知晓",
    "快速知晓": "快速知晓",
    "view_settings": "查看设置",
    "查看设置": "查看设置",
    "complete_preferences": "完善偏好",
    "完善偏好": "完善偏好",
    "reveal_answer": "查看答案",
    "查看答案": "查看答案",
    "next_question": "下一题",
    "下一题": "下一题",
    "end_learning": "结束学习",
    "结束学习": "结束学习",
    "switch_quiet_mode": "切换到安静模式",
    "switch_active_mode": "切换到积极模式",
    "modify_delivery_time": "修改推送时间",
}

FEEDBACK_ACTION_TO_TEXT = {
    "feedback_useful": "有用",
    "有帮助": "有用",
    "feedback_wrong_category": "分类不对",
    "分类不对": "分类不对",
    "feedback_too_long": "没用",
    "太长了": "没用",
}


def action_to_text(action: IncomingAction) -> str:
    if action.action_key == "send_text":
        text = action.value.get("text")
        return str(text).strip() if text is not None else ""
    if action.action_key in ACTION_TO_TEXT:
        return ACTION_TO_TEXT[action.action_key]
    if action.action_key in FEEDBACK_ACTION_TO_TEXT:
        base_text = FEEDBACK_ACTION_TO_TEXT[action.action_key]
        position = _position(action.value)
        return f"{base_text} {position}" if position else base_text
    return ""


def _position(value: dict) -> int | None:
    raw = value.get("position")
    if isinstance(raw, int) and raw > 0:
        return raw
    if isinstance(raw, str) and raw.isdigit() and int(raw) > 0:
        return int(raw)
    return None
