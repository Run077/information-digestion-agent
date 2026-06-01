from app.brain.classifier import ContentClassifier
from app.brain.deepseek import DeepSeekClient, DeepSeekConfig
from app.brain.provider import DeepSeekBrainProvider, MockBrainProvider
from app.brain.question_generator import (
    DeepSeekQuestionGenerator,
    MockQuestionGenerator,
    QuestionGenerator,
)
from app.settings import Settings


def build_classifier(settings: Settings) -> ContentClassifier:
    if settings.brain_provider == "mock":
        return ContentClassifier(MockBrainProvider())
    if settings.brain_provider == "deepseek":
        return ContentClassifier(DeepSeekBrainProvider(_deepseek_client(settings)))
    raise ValueError(f"Unsupported BRAIN_PROVIDER: {settings.brain_provider}")


def build_question_generator(settings: Settings) -> QuestionGenerator:
    if settings.brain_provider == "mock":
        return MockQuestionGenerator()
    if settings.brain_provider == "deepseek":
        return DeepSeekQuestionGenerator(_deepseek_client(settings))
    raise ValueError(f"Unsupported BRAIN_PROVIDER: {settings.brain_provider}")


def _deepseek_client(settings: Settings) -> DeepSeekClient:
    return DeepSeekClient(
        DeepSeekConfig(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            model=settings.deepseek_model,
            timeout_seconds=settings.deepseek_timeout_seconds,
        )
    )
