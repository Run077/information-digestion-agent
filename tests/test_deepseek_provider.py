import asyncio
import json

import httpx

from app.brain.context import ClassificationContext
from app.brain.deepseek import DeepSeekClient, DeepSeekConfig, DeepSeekError
from app.brain.provider import DeepSeekBrainProvider
from app.brain.question_generator import DeepSeekQuestionGenerator, build_evidence_chunks
from app.models.content import Content


def _client(payload: dict) -> DeepSeekClient:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps(payload, ensure_ascii=False)}}
                ]
            },
        )

    return DeepSeekClient(
        DeepSeekConfig(
            api_key="test-key",
            base_url="https://api.deepseek.com",
            model="deepseek-v4-flash",
        ),
        transport=httpx.MockTransport(handler),
    )


def test_deepseek_classifier_parses_structured_decision() -> None:
    provider = DeepSeekBrainProvider(
        _client(
            {
                "queue_type": "deep_learning",
                "content_type": "tutorial",
                "value_score": 88,
                "timeliness_score": 35,
                "summary": "摘要",
                "classification_reason": "适合系统学习",
            }
        )
    )

    decision = asyncio.run(
        provider.classify(
            ClassificationContext(
                title="Harness 教程",
                source_text="正文",
                source_platform="wechat_article",
                source_type="direct",
                confidence_level="A",
            )
        )
    )

    assert decision.queue_type == "deep_learning"
    assert decision.value_score == 88


def test_deepseek_question_generator_locates_verbatim_citations() -> None:
    source_text = "第一段介绍执行环境。第二段介绍上下文管理。第三段介绍验证和治理。"
    generator = DeepSeekQuestionGenerator(
        _client(
            {
                "questions": [
                    {
                        "question": "执行环境是什么？",
                        "answer": "执行环境是 Agent 工作的边界。",
                        "citation_id": "E1",
                    },
                    {
                        "question": "上下文管理是什么？",
                        "answer": "管理模型应该看到的信息。",
                        "citation_id": "E1",
                    },
                    {
                        "question": "为什么需要治理？",
                        "answer": "为了让 Agent 可靠行动。",
                        "citation_id": "E1",
                    },
                ]
            }
        )
    )
    content = Content(
        title="Harness 教程",
        source_text=source_text,
        confidence_level="A",
        queue_type="deep_learning",
    )

    questions = asyncio.run(generator.generate(content))

    assert len(questions) == 3
    assert questions[1].citation_start == 0
    assert questions[1].citation_text == source_text


def test_evidence_chunks_keep_source_offsets() -> None:
    source_text = "a" * 500 + "b" * 120

    chunks = build_evidence_chunks(source_text)

    assert len(chunks) == 2
    assert chunks[0].citation_id == "E1"
    assert chunks[0].start == 0
    assert chunks[0].end == 500
    assert chunks[1].citation_id == "E2"
    assert chunks[1].start == 500
    assert chunks[1].end == 620
    assert source_text[chunks[1].start : chunks[1].end] == chunks[1].text


def test_deepseek_question_generator_rejects_unknown_citation_id() -> None:
    generator = DeepSeekQuestionGenerator(
        _client(
            {
                "questions": [
                    {
                        "question": "问题",
                        "answer": "答案",
                        "citation_id": "E404",
                    }
                ]
            }
        )
    )
    content = Content(
        title="Harness 教程",
        source_text="原文内容",
        confidence_level="A",
        queue_type="deep_learning",
    )

    try:
        asyncio.run(generator.generate(content))
    except ValueError as exc:
        assert "Unknown citation_id" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_deepseek_client_rejects_empty_content() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})

    client = DeepSeekClient(
        DeepSeekConfig(
            api_key="test-key",
            base_url="https://api.deepseek.com",
            model="deepseek-v4-flash",
        ),
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(client.complete_json(system_prompt="system", user_prompt="user"))
    except DeepSeekError as exc:
        assert "empty content" in str(exc)
    else:
        raise AssertionError("Expected DeepSeekError")
