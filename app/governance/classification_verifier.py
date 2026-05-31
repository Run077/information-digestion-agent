from app.brain.schema import ClassificationDecision
from app.governance.confidence import ConfidenceLevel

ALLOWED_QUEUES = {"quick_awareness", "deep_learning", "low_value_archive"}


class ClassificationRejected(ValueError):
    pass


def verify_classification(
    decision: ClassificationDecision, confidence_level: str
) -> None:
    confidence = ConfidenceLevel(confidence_level)
    if decision.queue_type not in ALLOWED_QUEUES:
        raise ClassificationRejected("Classification queue is not allowed.")
    if not isinstance(decision.value_score, int) or not 0 <= decision.value_score <= 100:
        raise ClassificationRejected("Value score must be an integer from 0 to 100.")
    if not isinstance(decision.timeliness_score, int) or not 0 <= decision.timeliness_score <= 100:
        raise ClassificationRejected("Timeliness score must be an integer from 0 to 100.")
    if not decision.classification_reason.strip():
        raise ClassificationRejected("Classification reason must not be empty.")
    if decision.queue_type == "deep_learning" and confidence != ConfidenceLevel.A:
        raise ClassificationRejected("Only A-level source content may enter deep learning.")
    if confidence in {ConfidenceLevel.C, ConfidenceLevel.D} and decision.summary.strip():
        raise ClassificationRejected("C/D-level content must not receive a definite summary.")
