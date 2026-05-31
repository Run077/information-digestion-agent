from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class FetchResult:
    requested_url: str
    resolved_url: str
    text: str


class HttpHtmlFetcher:
    async def fetch(self, url: str) -> FetchResult:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 Chrome/136.0 Safari/537.36"
            )
        }
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=12.0, headers=headers
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
        return FetchResult(
            requested_url=url,
            resolved_url=str(response.url),
            text=response.text,
        )
