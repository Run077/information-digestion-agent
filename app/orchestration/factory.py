from app.brain.factory import build_classifier, build_question_generator
from app.orchestration.content_pipeline import ContentPipeline
from app.services.learning_service import LearningQuestionService
from app.settings import Settings


def build_content_pipeline(settings: Settings) -> ContentPipeline:
    return ContentPipeline(
        classifier=build_classifier(settings),
        learning_service=LearningQuestionService(build_question_generator(settings)),
    )
