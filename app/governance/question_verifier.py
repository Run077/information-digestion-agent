from app.brain.question_schema import LearningQuestionCandidate
from app.models.content import Content


class QuestionRejected(ValueError):
    pass


def verify_question_generation_allowed(content: Content) -> None:
    if content.confidence_level != "A":
        raise QuestionRejected("Only A-level content may generate learning questions.")
    if content.queue_type != "deep_learning":
        raise QuestionRejected("Only Deep Learning content may generate learning questions.")


def verify_question_candidate(
    candidate: LearningQuestionCandidate, source_text: str
) -> None:
    if not candidate.question.strip():
        raise QuestionRejected("Question must not be empty.")
    if not candidate.answer.strip():
        raise QuestionRejected("Answer must not be empty.")
    if not candidate.citation_text.strip():
        raise QuestionRejected("Citation must not be empty.")
    if not 0 <= candidate.citation_start < candidate.citation_end <= len(source_text):
        raise QuestionRejected("Citation positions are outside the source text.")
    if source_text[candidate.citation_start : candidate.citation_end] != candidate.citation_text:
        raise QuestionRejected("Citation positions do not match the source text.")
