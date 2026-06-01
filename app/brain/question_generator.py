from dataclasses import dataclass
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
        evidence_chunks = build_evidence_chunks(content.source_text[:12000])
        evidence_by_id = {chunk.citation_id: chunk for chunk in evidence_chunks}
        payload = await self.client.complete_json(
            system_prompt=QUESTION_SYSTEM_PROMPT,
            user_prompt=(
                f"title: {content.title}\n\n"
                "evidence_chunks:\n"
                + "\n\n".join(
                    f"[{chunk.citation_id}]\n{chunk.text}" for chunk in evidence_chunks
                )
            ),
        )
        raw_questions = payload.get("questions")
        if not isinstance(raw_questions, list):
            raise ValueError("Question output must contain a questions array.")
        questions = []
        for item in raw_questions[:5]:
            if not isinstance(item, dict):
                raise ValueError("Each generated question must be an object.")
            citation_id = str(item.get("citation_id", ""))
            chunk = evidence_by_id.get(citation_id)
            if chunk is None:
                raise ValueError(f"Unknown citation_id: {citation_id}")
            questions.append(
                LearningQuestionCandidate(
                    question=str(item.get("question", "")),
                    answer=str(item.get("answer", "")),
                    citation_text=chunk.text,
                    citation_start=chunk.start,
                    citation_end=chunk.end,
                )
            )
        return questions


@dataclass(frozen=True)
class EvidenceChunk:
    citation_id: str
    text: str
    start: int
    end: int


def build_evidence_chunks(source_text: str, *, chunk_size: int = 500) -> list[EvidenceChunk]:
    chunks = []
    for index, start in enumerate(range(0, len(source_text), chunk_size), start=1):
        end = min(start + chunk_size, len(source_text))
        text = source_text[start:end]
        if text.strip():
            chunks.append(
                EvidenceChunk(
                    citation_id=f"E{index}",
                    text=text,
                    start=start,
                    end=end,
                )
            )
    return chunks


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
- citation_id: exactly one evidence chunk ID such as E1
Use distinct, high-value ideas. Select citation_id only from the provided evidence_chunks.
Do not copy or modify evidence text. Do not include markdown."""
