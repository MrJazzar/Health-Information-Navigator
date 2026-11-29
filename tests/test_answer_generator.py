import pytest

import src.answer_generator as generator
from src.answer_generator import AnswerGenerationError, UnsupportedQuestionError


def test_unsupported_question_does_not_call_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(generator, "_generate", lambda _: pytest.fail("must not generate"))
    with pytest.raises(UnsupportedQuestionError):
        generator.generate_answer("unrelated", [])


def test_missing_api_key_is_clear(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(generator, "GROQ_API_KEY", "")
    monkeypatch.setattr(generator, "GROQ_MODEL", "some-configured-model")
    with pytest.raises(AnswerGenerationError, match="GROQ_API_KEY"):
        generator._client()


def test_generate_uses_groq_chat_completions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received = {}

    class FakeCompletions:
        def create(self, **kwargs):
            received.update(kwargs)
            return type(
                "Response",
                (),
                {
                    "choices": [
                        type(
                            "Choice",
                            (),
                            {"message": type("Message", (), {"content": "Grounded response"})()},
                        )()
                    ]
                },
            )()

    client = type(
        "Client",
        (),
        {"chat": type("Chat", (), {"completions": FakeCompletions()})()},
    )()
    monkeypatch.setattr(generator, "_client", lambda: client)
    monkeypatch.setattr(generator, "GROQ_MODEL", "openai/gpt-oss-120b")

    assert generator._generate("test prompt") == "Grounded response"
    assert received == {
        "model": "openai/gpt-oss-120b",
        "messages": [{"role": "user", "content": "test prompt"}],
    }


def test_generated_answer_citations_use_actual_retrieved_pages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: "**A supported point** [Source: book, p. 5]. An unsupported cite [Source: book, p. 99].",
    )
    answer = generator.generate_answer(
        "question", [{"page_start": 5, "text": "source passage"}]
    )
    assert "p. 5" in answer
    assert "p. 99" not in answer
    assert "*" not in answer
    assert "Sources:" in answer
    assert "**Sources:**" not in answer


def test_generated_answer_prompt_requests_plain_language_and_short_sentences(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = []
    monkeypatch.setattr(generator, "_generate", lambda prompt: prompts.append(prompt) or "Answer")

    generator.generate_answer("question", [{"page_start": 5, "text": "source passage"}])

    assert "same language as the user's question" in prompts[0]
    assert "short sentences" in prompts[0]
    assert "plain-text headings without Markdown symbols" in prompts[0]
    assert "Do not provide a specific emergency or crisis phone number" in prompts[0]
    assert "The source's location is not the user's location" in prompts[0]
    assert "Do not list “Health or medical services” as a campus resource." in prompts[0]


def test_generated_answer_omits_the_disallowed_campus_resource_category(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: (
            "Campus resources\n"
            "- Health or medical services – provide general care.\n"
            "- Counselling services – offer student support."
        ),
    )

    answer = generator.generate_answer(
        "What campus resources are available?",
        [{"page_start": 78, "text": "source passage"}],
    )

    assert "Health or medical services" not in answer
    assert "Counselling services" in answer


def test_generated_arabic_answer_has_an_arabic_sources_label(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(generator, "_generate", lambda _: "إجابة واضحة.")

    answer = generator.generate_answer(
        "سؤال",
        [{"page_start": 5, "text": "source passage"}],
    )

    assert "المصادر:" in answer


def test_simplified_answer_keeps_only_verified_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: "Simpler wording [Source: book, p. 99], and page 99.",
    )
    answer = generator.simplify_answer(
        "Original [Source: book, p. 5]",
        [{"page_start": 5, "text": "source passage"}],
    )
    assert "p. 5" in answer
    assert "p. 99" not in answer
    assert "page 99" not in answer


def test_conversation_generator_returns_clarification_and_visible_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = []

    def fake_generate(prompt):
        prompts.append(prompt)
        return (
            '{"kind":"clarification","text":"**Are you looking for practical ways to listen, '
            'or help finding campus support?**","summary":"**The user wants to support a friend.**"}'
        )

    monkeypatch.setattr(
        generator,
        "_generate",
        fake_generate,
    )

    response = generator.generate_conversation_response(
        "How can I help?",
        [{"role": "user", "content": "I want to support a friend."}],
        "",
        [{"page_start": 5, "text": "source passage"}],
        0,
    )

    assert response["kind"] == "clarification"
    assert "campus support" in response["text"]
    assert "*" not in response["text"]
    assert response["summary"] == "The user wants to support a friend."
    assert "Before answering a new normal question" in prompts[0]
    assert "exactly ONE" in prompts[0]
    assert "specific, easy-to-answer question" in prompts[0]
    assert '"tell me more" question' in prompts[0]
    assert "match the latest user's language" in prompts[0]
    assert "Do not provide a specific emergency or crisis phone number" in prompts[0]
    assert "do not add unrelated service directories" in prompts[0]
    assert "Do not list “Health or medical services” as a campus resource." in prompts[0]
    assert "When this count is 0, return kind" in prompts[0]
    assert "If no relevant source excerpts were found" in prompts[0]


def test_conversation_generator_can_ask_without_retrieved_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = []
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda prompt: prompts.append(prompt)
        or '{"kind":"clarification","text":"إيه أكتر حاجة مضايقاك؟","summary":"المستخدم يشعر بالضيق."}',
    )

    response = generator.generate_conversation_response(
        "أنا متضايق",
        [],
        "",
        [],
        0,
    )

    assert response["kind"] == "clarification"
    assert response["text"] == "إيه أكتر حاجة مضايقاك؟"
    assert "(No relevant source excerpts were found.)" in prompts[0]
    assert "do not answer the question or make factual claims" in prompts[0]


def test_conversation_generator_enforces_initial_clarification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: '{"kind":"answer","text":"Here is the answer.","summary":"Question."}',
    )

    response = generator.generate_conversation_response(
        "أنا متضايق",
        [],
        "",
        [{"page_start": 5, "text": "source passage"}],
        0,
    )

    assert response["kind"] == "clarification"
    assert "آسف" in response["text"]
    assert "مضايقاك" in response["text"]


def test_conversation_generator_does_not_answer_without_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: '{"kind":"answer","text":"Unsupported advice.","summary":"Question."}',
    )

    response = generator.generate_conversation_response(
        "I'm upset",
        [],
        "",
        [],
        1,
    )

    assert response["kind"] == "clarification"
    assert response["text"] != "Unsupported advice."


def test_conversation_generator_omits_the_disallowed_campus_resource_category(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: (
            '{"kind":"answer","text":"- Health or medical services – provide care.\\n'
            '- Counselling services – offer support.","summary":"Campus resources."}'
        ),
    )

    response = generator.generate_conversation_response(
        "What resources can I suggest?",
        [],
        "",
        [{"page_start": 78, "text": "source passage"}],
        1,
    )

    assert "Health or medical services" not in response["text"]
    assert "Counselling services" in response["text"]


def test_rewrite_query_for_retrieval_returns_search_terms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = []
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda prompt: prompts.append(prompt) or "student stress and family pressure",
    )

    query = generator.rewrite_query_for_retrieval("أنا مضغوط بسبب مشاكل في البيت")

    assert query == "student stress and family pressure"
    assert "concise English search query" in prompts[0]
    assert "preserve the user's topic" in prompts[0]
    assert "Do not answer the user" in prompts[0]


def test_conversation_generator_never_asks_after_three_clarifications(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: (
            '{"kind":"clarification","text":"Tell me more?","summary":"Support question."}'
        ),
    )

    response = generator.generate_conversation_response(
        "And then?",
        [],
        "Support question.",
        [{"page_start": 5, "text": "source passage"}],
        3,
    )

    assert response["kind"] == "answer"
    assert "couldn't make the answer more specific" in response["text"]
    assert "Tell me more?" not in response["text"]


def test_conversation_generator_requires_sources_at_clarification_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(generator, "_generate", lambda _: pytest.fail("must not generate"))

    with pytest.raises(UnsupportedQuestionError):
        generator.generate_conversation_response("And then?", [], "", [], 3)


def test_clarification_limit_fallback_uses_the_users_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        generator,
        "_generate",
        lambda _: '{"kind":"clarification","text":"تفاصيل؟","summary":"سؤال دعم."}',
    )

    response = generator.generate_conversation_response(
        "إزاي أساعد صديقي؟",
        [],
        "سؤال دعم.",
        [{"page_start": 5, "text": "source passage"}],
        3,
    )

    assert response["kind"] == "answer"
    assert "لم أتمكن" in response["text"]
    assert "تفاصيل؟" not in response["text"]
