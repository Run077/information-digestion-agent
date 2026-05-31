import asyncio

from app.brain.classifier import ContentClassifier
from app.brain.context import ClassificationContext
from app.brain.provider import MockBrainProvider
from app.brain.schema import ClassificationDecision
from app.models.content import Content


def _content(**overrides: object) -> Content:
    values = {
        "user_id": "ou_123",
        "original_url": "https://mp.weixin.qq.com/s/abc",
        "normalized_url": "https://mp.weixin.qq.com/s/abc",
        "source_platform": "wechat_article",
        "source_type": "direct",
        "title": "A useful tutorial",
        "source_text": "This tutorial explains a practical framework.",
        "confidence_level": "A",
        "confidence_reason": "Full source recovered.",
        "queue_type": "deep_learning_candidate",
    }
    values.update(overrides)
    return Content(**values)


def test_mock_provider_routes_tutorial_to_deep_learning() -> None:
    classifier = ContentClassifier(MockBrainProvider())
    content = _content()

    result = asyncio.run(classifier.classify(content))

    assert result.succeeded is True
    assert content.queue_type == "deep_learning"
    assert content.content_type == "tutorial"
    assert content.value_score == 82


def test_verifier_rejects_deep_learning_for_b_level_content() -> None:
    classifier = ContentClassifier(MockBrainProvider())
    content = _content(confidence_level="B")

    result = asyncio.run(classifier.classify(content))

    assert result.succeeded is False
    assert "Only A-level" in result.error
    assert content.queue_type == "deep_learning_candidate"


class InvalidProvider:
    name = "invalid"
    version = "0.1.0"

    async def classify(
        self, context: ClassificationContext
    ) -> ClassificationDecision:
        return ClassificationDecision(
            queue_type="deep_learning",
            content_type="tutorial",
            value_score=101,
            timeliness_score=20,
            summary="Summary",
            classification_reason="Invalid score for verifier test.",
        )


def test_verifier_rejects_invalid_provider_score() -> None:
    classifier = ContentClassifier(InvalidProvider())
    content = _content()

    result = asyncio.run(classifier.classify(content))

    assert result.succeeded is False
    assert "Value score" in result.error
