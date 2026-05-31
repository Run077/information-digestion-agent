from html.parser import HTMLParser


class PublicHtmlExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, str]] = []
        self._text_by_id: dict[str, list[str]] = {}
        self._title_parts: list[str] = []
        self._metadata: dict[str, str] = {}

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        values = {key: value or "" for key, value in attrs}
        element_id = values.get("id", "")
        self._stack.append((tag, element_id))
        if tag == "meta":
            key = values.get("property") or values.get("name")
            if key:
                self._metadata[key] = values.get("content", "")

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        if any(tag == "title" for tag, _ in self._stack):
            self._title_parts.append(text)
        for _, element_id in self._stack:
            if element_id:
                self._text_by_id.setdefault(element_id, []).append(text)

    @property
    def title(self) -> str:
        return " ".join(self._title_parts)

    def text_by_id(self, element_id: str) -> str:
        return "\n".join(self._text_by_id.get(element_id, []))

    def metadata(self, key: str) -> str:
        return self._metadata.get(key, "").strip()

    def has_id(self, element_id: str) -> bool:
        return element_id in self._text_by_id


def extract_public_html(html: str) -> PublicHtmlExtractor:
    extractor = PublicHtmlExtractor()
    extractor.feed(html)
    return extractor
