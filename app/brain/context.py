from dataclasses import dataclass

from app.models.content import Content


@dataclass(frozen=True)
class ClassificationContext:
    title: str
    source_text: str
    source_platform: str
    source_type: str
    confidence_level: str


def build_classification_context(content: Content) -> ClassificationContext:
    return ClassificationContext(
        title=content.title,
        source_text=content.source_text[:12000],
        source_platform=content.source_platform,
        source_type=content.source_type,
        confidence_level=content.confidence_level,
    )
