import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.parsers.base import SourcePlatform

URL_PATTERN = re.compile(
    r"(?:"
    r"https?://[^\s<>'\"\]\)]+"
    r"|"
    r"(?:mp\.weixin\.qq\.com|(?:www\.)?xiaohongshu\.com|(?:www\.)?xhslink\.com)"
    r"[^\s<>'\"\]\)]*"
    r")",
    re.IGNORECASE,
)
XIAOHONGSHU_TRACKING_KEYS = {
    "app_platform",
    "app_version",
    "share_from_user_hidden",
    "xsec_source",
    "xsec_token",
    "author_share",
    "xhsshare",
    "shareRedId",
    "apptime",
    "share_id",
}


def extract_first_url(text: str) -> str | None:
    match = URL_PATTERN.search(text)
    if not match:
        return None
    url = match.group(0).rstrip(".,;!?，。；！？")
    return url if url.lower().startswith(("http://", "https://")) else f"https://{url}"


def detect_platform(url: str) -> SourcePlatform:
    hostname = (urlparse(url).hostname or "").lower()
    if hostname == "mp.weixin.qq.com":
        return SourcePlatform.WECHAT_ARTICLE
    if hostname == "xhslink.com" or hostname.endswith(".xhslink.com"):
        return SourcePlatform.XIAOHONGSHU
    if hostname == "xiaohongshu.com" or hostname.endswith(".xiaohongshu.com"):
        return SourcePlatform.XIAOHONGSHU
    return SourcePlatform.UNSUPPORTED


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if detect_platform(url) != SourcePlatform.XIAOHONGSHU:
        return urlunparse(parsed._replace(fragment=""))

    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key not in XIAOHONGSHU_TRACKING_KEYS
    ]
    return urlunparse(parsed._replace(query=urlencode(query), fragment=""))
