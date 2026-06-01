from typing import Protocol

from app.brain.deepseek import DeepSeekClient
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


class DeepSeekQuestionGenerator:
    name = "deepseek"
    version = "0.1.0"

    def __init__(self, client: DeepSeekClient) -> None:
        self.client = client

    async def generate(self, content: Content) -> list[LearningQuestionCandidate]:
        payload = await self.client.complete_json(
            system_prompt=QUESTION_SYSTEM_PROMPT,
            user_prompt=f"title: {content.title}\n\nsource_text:\n{content.source_text[:12000]}",
        )
        raw_questions = payload.get("questions")
        if not isinstance(raw_questions, list):
            raise ValueError("Question output must contain a questions array.")
        questions = []
        for item in raw_questions[:5]:
            if not isinstance(item, dict):
                raise ValueError("Each generated question must be an object.")
            citation_text = str(item.get("citation_text", "")).strip()
            citation_start = content.source_text.find(citation_text)
            questions.append(
                LearningQuestionCandidate(
                    question=str(item.get("question", "")),
                    answer=str(item.get("answer", "")),
                    citation_text=citation_text,
                    citation_start=citation_start,
                    citation_end=citation_start + len(citation_text),
                )
            )
        return questions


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


QUESTION_SYSTEM_PROMPT = """You generate learning questions from one saved article.
Return one JSON object only with a questions array containing 3 to 5 items.
Each item must contain:
- question: a useful comprehension or application question in Chinese
- answer: a concise answer grounded in the source article
- citation_text: one short verbatim excerpt copied exactly from source_text
Use distinct, high-value ideas. Never fabricate citation_text. Do not include markdown."""
