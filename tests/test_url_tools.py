from app.parsers.base import SourcePlatform
from app.parsers.url_tools import detect_platform, extract_first_url, normalize_url


def test_extract_first_url_from_shared_text() -> None:
    text = "这篇不错 https://mp.weixin.qq.com/s/abc123 可以看看"

    assert extract_first_url(text) == "https://mp.weixin.qq.com/s/abc123"


def test_detect_platform_for_supported_sources() -> None:
    assert (
        detect_platform("https://mp.weixin.qq.com/s/abc")
        == SourcePlatform.WECHAT_ARTICLE
    )
    assert (
        detect_platform("https://www.xiaohongshu.com/explore/123")
        == SourcePlatform.XIAOHONGSHU
    )


def test_normalize_xiaohongshu_url_removes_share_tracking() -> None:
    url = (
        "https://www.xiaohongshu.com/explore/123?xsec_token=secret"
        "&share_id=456&keep=yes#fragment"
    )

    assert normalize_url(url) == "https://www.xiaohongshu.com/explore/123?keep=yes"
