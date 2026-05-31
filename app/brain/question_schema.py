from dataclasses import dataclass


@dataclass(frozen=True)
class LearningQuestionCandidate:
    question: str
    answer: str
    citation_text: str
    citation_start: int
    citation_end: int
