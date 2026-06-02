HELP_TEXT = """我可以帮你整理分享内容。

当前可用指令：
- 帮助
- 查看设置
- 查看学习题
- 开始学习
- 查看答案
- 下一题
- 结束学习
- 今晚跳过
- 测试晚间推送
- 测试快速知晓简报
- 切换到安静模式
- 切换到积极模式
"""


def reply_for_text(text: str) -> str:
    normalized = text.strip()
    if normalized == "帮助":
        return HELP_TEXT
    if normalized == "查看设置":
        return "当前为安静模式。推送时间设置将在后续版本开放。"
    if normalized == "切换到安静模式":
        return "已收到。安静模式的持久化设置将在下一阶段接入。"
    if normalized == "切换到积极模式":
        return "已收到。积极模式的持久化设置将在下一阶段接入。"
    return "已收下。我会整理好，在合适的时间提醒你。"
