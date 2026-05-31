from app.services.command_service import reply_for_text


def test_help_command_lists_supported_commands() -> None:
    reply = reply_for_text("帮助")
    assert "查看设置" in reply
    assert "切换到安静模式" in reply


def test_unknown_text_receives_quiet_mode_confirmation() -> None:
    reply = reply_for_text("https://example.com/article")
    assert reply == "已收下。我会整理好，在合适的时间提醒你。"
