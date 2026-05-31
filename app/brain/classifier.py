from dataclasses import dataclass

from app.brain.context import build_classification_context
from app.brain.provider import BrainProvider
from app.governance.classification_verifier import verify_classification
from app.models.content import Content


@dataclass(frozen=True)
class ClassificationResult:
    succeeded: bool
    provider_name: str
    provider_version: str
    error: str = ""


class ContentClassifier:
    def __init__(self, provider: BrainProvider) -> None:
        self.provider = provider

    async def classify(self, content: Content) -> ClassificationResult:
        try:
            decision = await self.provider.classify(build_classification_context(content))
            verify_classification(decision, content.confidence_level)
        except Exception as exc:
            return ClassificationResult(
                succeeded=False,
                provider_name=self.provider.name,
                provider_version=self.provider.version,
                error=str(exc),
            )

        content.queue_type = decision.queue_type
        content.content_type = decision.content_type
        content.value_score = decision.value_score
        content.timeliness_score = decision.timeliness_score
        content.summary = decision.summary
        content.classification_reason = decision.classification_reason
        return ClassificationResult(
            succeeded=True,
            provider_name=self.provider.name,
            provider_version=self.provider.version,
        )
