from typing import Any

from app.models.content import Content


def build_quick_awareness_digest_card(items: list[Content]) -> dict[str, Any]:
    elements: list[dict[str, Any]] = [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"早上好，昨天有 {len(items)} 条值得快速了解的信息。",
            },
        }
    ]
    for position, item in enumerate(items, start=1):
        elements.extend(
            [
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": (
                            f"**{position}. {item.title or '未命名内容'}**\n"
                            f"摘要：{item.summary or '暂无摘要'}\n"
                            "为什么值得关注："
                            f"时效性 {item.timeliness_score}，价值 {item.value_score}"
                        ),
                    },
                },
                {"tag": "action", "actions": build_feedback_actions(position)},
            ]
        )
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "blue",
            "title": {"tag": "plain_text", "content": "快速知晓"},
        },
        "elements": elements,
    }


def build_learning_card(text: str) -> dict[str, Any] | None:
    if text.startswith("深度学习"):
        return _card(
            title="深度学习",
            body=text,
            actions=[
                _button("查看答案", "reveal_answer", primary=True),
                _button("结束学习", "end_learning"),
            ],
        )
    if "【参考答案】" in text:
        return _card(
            title=_first_line(text, default="参考答案"),
            body=text,
            actions=[
                _button("下一题", "next_question", primary=True),
                _button("结束学习", "end_learning"),
            ],
        )
    return None


def build_settings_card(text: str) -> dict[str, Any] | None:
    if not text.startswith("当前设置"):
        return None
    return _card(
        title="当前设置",
        body=text,
        actions=[
            _button("安静模式", "switch_quiet_mode"),
            _button("积极模式", "switch_active_mode", primary=True),
            _button("修改时间", "modify_delivery_time"),
        ],
    )


def build_onboarding_card(text: str) -> dict[str, Any] | None:
    if text.startswith("第 1/3 题"):
        return _card(
            title="完善偏好",
            body=text,
            actions=[
                _button("1 AI 新闻", "send_text", primary=True, extra={"text": "1"}),
                _button("2 产品案例", "send_text", extra={"text": "2"}),
                _button("3 技术方法", "send_text", extra={"text": "3"}),
                _button("4 城市美食", "send_text", extra={"text": "4"}),
                _button("5 育儿家庭", "send_text", extra={"text": "5"}),
                _button("6 认知建议", "send_text", extra={"text": "6"}),
            ],
        )
    if text.startswith("第 2/3 题"):
        return _card(
            title="完善偏好",
            body=text,
            actions=[
                _button("1 跟进资讯", "send_text", primary=True, extra={"text": "1"}),
                _button("2 系统学习", "send_text", extra={"text": "2"}),
                _button("3 发现体验", "send_text", extra={"text": "3"}),
                _button("4 沉淀观点", "send_text", extra={"text": "4"}),
            ],
        )
    if text.startswith("第 3/3 题"):
        return _card(
            title="完善偏好",
            body=text,
            actions=[
                _button("使用默认时间", "send_text", primary=True, extra={"text": "1"}),
                _button("自定义时间", "send_text", extra={"text": "2"}),
            ],
        )
    if text.startswith("引导已完成") or text.startswith("画像偏好已保存"):
        return _card(title="完善偏好", body=text, actions=[])
    return None


def build_feedback_actions(position: int | None = None) -> list[dict[str, Any]]:
    value = {"position": position} if position else {}
    return [
        _button("有帮助", "feedback_useful", primary=True, extra=value),
        _button("分类不对", "feedback_wrong_category", extra=value),
        _button("太长了", "feedback_too_long", extra=value),
    ]


def _card(
    *, title: str, body: str, actions: list[dict[str, Any]]
) -> dict[str, Any]:
    elements: list[dict[str, Any]] = [
        {
            "tag": "div",
            "text": {"tag": "lark_md", "content": body},
        }
    ]
    if actions:
        elements.extend(
            [
                {"tag": "hr"},
                {"tag": "action", "actions": actions},
            ]
        )
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "blue",
            "title": {"tag": "plain_text", "content": title},
        },
        "elements": elements,
    }


def _button(
    label: str,
    action_key: str,
    *,
    primary: bool = False,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    value = {"action": action_key}
    if extra:
        value.update(extra)
    return {
        "tag": "button",
        "text": {"tag": "plain_text", "content": label},
        "type": "primary" if primary else "default",
        "value": value,
    }


def _first_line(text: str, *, default: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return default
