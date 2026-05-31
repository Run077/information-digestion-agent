from dataclasses import dataclass


@dataclass(frozen=True)
class ClassificationDecision:
    queue_type: str
    content_type: str
    value_score: int
    timeliness_score: int
    summary: str
    classification_reason: str
