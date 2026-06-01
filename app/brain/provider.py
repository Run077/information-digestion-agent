from typing import Protocol

from app.brain.context import ClassificationContext
from app.brain.deepseek import DeepSeekClient
from app.brain.schema import ClassificationDecision


class BrainProvider(Protocol):
    name: str
    version: str

    async def classify(self, context: ClassificationContext) -> ClassificationDecision: ...


class MockBrainProvider:
    name = "mock_openai_compatible"
    version = "0.1.0"

    async def classify(self, context: ClassificationContext) -> ClassificationDecision:
        evidence = f"{context.title}\n{context.source_text}".lower()
        summary = _summary(context.source_text)
        if _contains_any(evidence, LEARNING_KEYWORDS):
            return ClassificationDecision(
                queue_type="deep_learning",
                content_type="tutorial",
                value_score=82,
                timeliness_score=35,
                summary=summary,
                classification_reason="The source contains tutorial, method, or framework signals.",
            )
        if _contains_any(evidence, NEWS_KEYWORDS):
            return ClassificationDecision(
                queue_type="quick_awareness",
                content_type="news",
                value_score=70,
                timeliness_score=82,
                summary=summary,
                classification_reason="The source contains release, update, or announcement signals.",
            )
        return ClassificationDecision(
            queue_type="low_value_archive",
            content_type="general",
            value_score=35,
            timeliness_score=20,
            summary=summary,
            classification_reason="The source has no strong learning or timeliness signals.",
        )


class DeepSeekBrainProvider:
    name = "deepseek"
    version = "0.1.0"

    def __init__(self, client: DeepSeekClient) -> None:
        self.client = client

    async def classify(self, context: ClassificationContext) -> ClassificationDecision:
        payload = await self.client.complete_json(
            system_prompt=CLASSIFICATION_SYSTEM_PROMPT,
            user_prompt=(
                f"source_platform: {context.source_platform}\n"
                f"source_type: {context.source_type}\n"
                f"confidence_level: {context.confidence_level}\n"
                f"title: {context.title}\n\n"
                f"source_text:\n{context.source_text}"
            ),
        )
        try:
            return ClassificationDecision(
                queue_type=str(payload["queue_type"]),
                content_type=str(payload["content_type"]),
                value_score=payload["value_score"],
                timeliness_score=payload["timeliness_score"],
                summary=str(payload["summary"]),
                classification_reason=str(payload["classification_reason"]),
            )
        except KeyError as exc:
            raise ValueError(f"Missing classification field: {exc.args[0]}") from exc


LEARNING_KEYWORDS = (
    "教程",
    "方法",
    "框架",
    "指南",
    "如何",
    "skill",
    "tutorial",
    "guide",
    "framework",
    "method",
)
NEWS_KEYWORDS = (
    "新闻",
    "发布",
    "更新",
    "上线",
    "宣布",
    "release",
    "update",
    "launch",
    "announce",
)

CLASSIFICATION_SYSTEM_PROMPT = """You classify saved social-media content for an information digestion assistant.
Return one JSON object only.
Required fields:
- queue_type: one of quick_awareness, deep_learning, low_value_archive
- content_type: concise category
- value_score: integer 0-100
- timeliness_score: integer 0-100
- summary: restrained summary grounded only in source_text
- classification_reason: concise explanation
Prefer deep_learning for durable tutorials, frameworks, methods, and analytical articles.
Prefer quick_awareness for time-sensitive news, releases, and updates.
Prefer low_value_archive for generic, repetitive, or low-signal material.
Do not invent unsupported facts."""


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _summary(source_text: str) -> str:
    compact = " ".join(source_text.split())
    return compact[:180]
