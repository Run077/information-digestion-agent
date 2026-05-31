from typing import Protocol

from app.brain.question_schema import LearningQuestionCandidate
from app.models.content import Content


class QuestionGenerator(Protocol):
    name: str
    version: str

    async def generate(self, content: Content) -> list[LearningQuestionCandidate]: ...


class MockQuestionGenerator:
    name = "mock_question_generator"
    version = "0.1.0"

    async def generate(self, content: Content) -> list[LearningQuestionCandidate]:
        excerpts = _select_excerpts(content.source_text, limit=3)
        return [
            LearningQuestionCandidate(
                question=f"问题 {position}：这段内容主要说明了什么？",
                answer=excerpt,
                citation_text=excerpt,
                citation_start=start,
                citation_end=start + len(excerpt),
            )
            for position, (start, excerpt) in enumerate(excerpts, start=1)
        ]


def _select_excerpts(source_text: str, *, limit: int) -> list[tuple[int, str]]:
    excerpts: list[tuple[int, str]] = []
    offset = 0
    for raw_paragraph in source_text.splitlines():
        paragraph = raw_paragraph.strip()
        start = source_text.find(paragraph, offset) if paragraph else -1
        if start >= 0:
            offset = start + len(paragraph)
        if len(paragraph) < 20:
            continue
        excerpt = paragraph[:240]
        if start not in {item[0] for item in excerpts}:
            excerpts.append((start, excerpt))
        if len(excerpts) == limit:
            return excerpts

    for marker in range(0, len(source_text), 80):
        excerpt = source_text[marker : marker + 80]
        if len(excerpt.strip()) < 20:
            continue
        if marker not in {item[0] for item in excerpts}:
            excerpts.append((marker, excerpt))
        if len(excerpts) == limit:
            break
    return excerpts
