from typing import Protocol

from app.brain.context import ClassificationContext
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


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _summary(source_text: str) -> str:
    compact = " ".join(source_text.split())
    return compact[:180]
