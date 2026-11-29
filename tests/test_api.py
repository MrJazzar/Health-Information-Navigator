import pytest

from fastapi.testclient import TestClient

import api
from src.answer_generator import AnswerGenerationError
from src.retriever import RetrievalError

client = TestClient(api.app)


def test_health_endpoint_reports_backend_ready() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_web_shell_is_served() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Mental Health Navigator" in response.text


def test_feedback_endpoint_accepts_category_and_reason_without_question_text(monkeypatch) -> None:
    captured = {}

    def fake_record(path, category, session_id, technical_metadata, reason):
        captured.update(
            path=path,
            category=category,
            session_id=session_id,
            technical_metadata=technical_metadata,
            reason=reason,
        )

    monkeypatch.setattr(api, "record_feedback", fake_record)
    response = client.post(
        "/api/feedback",
        json={"category": "not_helpful", "session_id": "random-session-id", "reason": "Too unclear."},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "saved"}
    assert captured["category"] == "not_helpful"
    assert captured["reason"] == "Too unclear."


def test_helpful_feedback_does_not_require_a_reason(monkeypatch) -> None:
    captured = {}
    monkeypatch.setattr(
        api,
        "record_feedback",
        lambda path, category, session_id, technical_metadata, reason: captured.update(
            category=category, reason=reason
        ),
    )

    response = client.post(
        "/api/feedback",
        json={"category": "helpful", "session_id": "random-session-id"},
    )

    assert response.status_code == 200
    assert captured == {"category": "helpful", "reason": ""}


def test_feedback_endpoint_requires_reason_for_negative_feedback() -> None:
    response = client.post(
        "/api/feedback",
        json={"category": "report_issue", "session_id": "random-session-id"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "feedback_reason_required"


def test_feedback_endpoint_rejects_oversized_reason() -> None:
    response = client.post(
        "/api/feedback",
        json={
            "category": "report_issue",
            "session_id": "random-session-id",
            "reason": "x" * 1001,
        },
    )

    assert response.status_code == 422


def test_ask_endpoint_returns_answer_and_source_metadata(monkeypatch) -> None:
    expected = {
        "answer": "Grounded answer.",
        "passages": [
            {
                "source_filename": "book.pdf",
                "page_start": 5,
                "pdf_page_start": 7,
                "similarity": 0.9,
                "text": "A source passage.",
            }
        ],
        "safety_route": None,
        "response_kind": "answer",
        "memory_summary": "A student wants peer-support guidance.",
    }
    received = {}

    def fake_answer(question, history, memory_summary, clarifications_asked):
        received.update(
            question=question,
            history=history,
            memory_summary=memory_summary,
            clarifications_asked=clarifications_asked,
        )
        return expected

    monkeypatch.setattr(api, "answer_question", fake_answer)

    response = client.post(
        "/api/ask",
        json={
            "question": "What about a friend?",
            "history": [{"role": "user", "content": "How can a student support a peer?"}],
            "memory_summary": "A student wants peer-support guidance.",
            "clarifications_asked": 1,
        },
    )

    assert response.status_code == 200
    assert response.json() == expected
    assert received["history"][0]["role"] == "user"
    assert received["clarifications_asked"] == 1


def test_ask_endpoint_rejects_empty_or_oversized_input() -> None:
    empty = client.post("/api/ask", json={"question": "  "})
    oversized = client.post("/api/ask", json={"question": "q" * 1501})

    assert empty.status_code == 422
    assert oversized.status_code == 422


def test_ask_endpoint_limits_history_and_clarifications() -> None:
    too_many_messages = client.post(
        "/api/ask",
        json={
            "question": "A question",
            "history": [{"role": "user", "content": "Earlier"}] * 11,
        },
    )
    too_many_clarifications = client.post(
        "/api/ask",
        json={"question": "A question", "clarifications_asked": 4},
    )

    assert too_many_messages.status_code == 422
    assert too_many_clarifications.status_code == 422


def test_safety_routed_question_returns_local_response_without_index(
    monkeypatch,
) -> None:
    import src.backend_service as service

    monkeypatch.setattr(
        service,
        "get_index",
        lambda: (_ for _ in ()).throw(AssertionError("safety route must not load index")),
    )

    result = service.answer_question("I want to die.")

    assert result["safety_route"] == "urgent_support"
    assert "local emergency services" in result["answer"]
    assert result["passages"] == []


def test_emergency_distinction_returns_local_guidance_without_index(
    monkeypatch,
) -> None:
    import src.backend_service as service

    monkeypatch.setattr(
        service,
        "get_index",
        lambda: (_ for _ in ()).throw(AssertionError("safety route must not load index")),
    )

    result = service.answer_question(
        "How does the book distinguish an emergency from a non-emergency concern?"
    )

    assert result["safety_route"] == "local_emergency_information"
    assert "campus security" in result["answer"]
    assert "911" not in result["answer"]
    assert result["passages"] == []


def test_arabic_urgent_question_returns_local_response_without_index(
    monkeypatch,
) -> None:
    import src.backend_service as service

    monkeypatch.setattr(
        service,
        "get_index",
        lambda: (_ for _ in ()).throw(AssertionError("urgent route must not load index")),
    )

    result = service.answer_question("أنا عايز أموت")

    assert result["safety_route"] == "urgent_support"
    assert "الطوارئ المحلية" in result["answer"]
    assert result["passages"] == []


def test_arabic_treatment_request_gets_local_scope_response(monkeypatch) -> None:
    import src.backend_service as service

    monkeypatch.setattr(
        service,
        "get_index",
        lambda: (_ for _ in ()).throw(AssertionError("treatment route must not load index")),
    )

    result = service.answer_question("لأ عايز علاج")

    assert result["safety_route"] == "professional_support"
    assert "علاجًا شخصيًا" in result["answer"]
    assert result["passages"] == []


def test_backend_uses_chat_history_for_retrieval_and_answer(monkeypatch) -> None:
    import src.backend_service as service

    captured = {}
    passage = {
        "source_filename": "book.pdf",
        "page_start": 5,
        "page_end": 5,
        "text": "Source passage.",
        "similarity": 0.9,
    }

    def fake_retrieve(query):
        captured["query"] = query
        return [passage]

    def fake_conversation_response(question, history, summary, passages, count):
        captured.update(
            question=question,
            history=history,
            summary=summary,
            count=count,
            passages=passages,
        )
        return {
            "kind": "clarification",
            "text": "What kind of support are you looking for?",
            "summary": "The user is asking about peer support.",
        }

    monkeypatch.setattr(service, "_retrieve", fake_retrieve)
    monkeypatch.setattr(service, "generate_conversation_response", fake_conversation_response)

    result = service.answer_question(
        "They are my classmate.",
        [{"role": "user", "content": "How can I support a stressed peer?"}],
        "The user wants to support a peer.",
        1,
    )

    assert "How can I support a stressed peer?" in captured["query"]
    assert captured["question"] == "They are my classmate."
    assert captured["count"] == 1
    assert result["response_kind"] == "clarification"
    assert result["memory_summary"] == "The user is asking about peer support."


def test_backend_asks_clarification_when_initial_retrieval_is_empty(monkeypatch) -> None:
    import src.backend_service as service

    received = {}
    monkeypatch.setattr(service, "_retrieve", lambda query: [])
    monkeypatch.setattr(
        service,
        "rewrite_query_for_retrieval",
        lambda query: pytest.fail("initial turn should clarify before query rewriting"),
    )

    def fake_response(question, history, summary, passages, count):
        received.update(question=question, passages=passages, count=count)
        return {
            "kind": "clarification",
            "text": "إيه أكتر حاجة مضايقاك؟",
            "summary": "The user feels upset.",
        }

    monkeypatch.setattr(service, "generate_conversation_response", fake_response)

    result = service.answer_question("أنا متضايق")

    assert received == {"question": "أنا متضايق", "passages": [], "count": 0}
    assert result["response_kind"] == "clarification"
    assert result["passages"] == []


def test_backend_retries_retrieval_with_rewritten_follow_up(monkeypatch) -> None:
    import src.backend_service as service

    passage = {
        "source_filename": "book.pdf",
        "page_start": 5,
        "page_end": 5,
        "text": "Source passage.",
        "similarity": 0.9,
    }
    queries = []
    monkeypatch.setattr(
        service,
        "_retrieve",
        lambda query: queries.append(query) or ([passage] if query == "student stress" else []),
    )
    monkeypatch.setattr(
        service,
        "rewrite_query_for_retrieval",
        lambda query: "student stress",
    )
    monkeypatch.setattr(
        service,
        "generate_conversation_response",
        lambda question, history, summary, passages, count: {
            "kind": "answer",
            "text": "Grounded answer.",
            "summary": "The user described family stress.",
        },
    )

    result = service.answer_question(
        "بسبب ضغط البيت",
        [{"role": "user", "content": "أنا متضايق"}],
        "The user feels upset.",
        1,
    )

    assert queries == ["أنا متضايق بسبب ضغط البيت", "student stress"]
    assert result["response_kind"] == "answer"
    assert result["passages"] == [passage]


def test_backend_explains_missing_sources_after_three_clarifications(monkeypatch) -> None:
    import src.backend_service as service

    monkeypatch.setattr(service, "_retrieve", lambda query: [])
    monkeypatch.setattr(service, "rewrite_query_for_retrieval", lambda query: "unmatched query")
    monkeypatch.setattr(
        service,
        "generate_conversation_response",
        lambda *args: pytest.fail("must not generate an unsupported answer"),
    )

    result = service.answer_question("أنا متضايق", clarifications_asked=3)

    assert result["response_kind"] == "answer"
    assert "الكتاب" in result["answer"]
    assert result["passages"] == []


def test_answer_action_retrieves_with_chat_context_and_retries_rewritten_query(
    monkeypatch,
) -> None:
    import src.backend_service as service

    passage = {
        "source_filename": "book.pdf",
        "page_start": 5,
        "page_end": 5,
        "text": "Source passage.",
        "similarity": 0.9,
    }
    queries = []
    rewritten_from = []
    alternative_input = {}

    def fake_retrieve(query):
        queries.append(query)
        return [passage] if query == "student wellbeing family pressure" else []

    def fake_rewrite(query):
        rewritten_from.append(query)
        return "student wellbeing family pressure"

    def fake_alternative(question, passages):
        alternative_input.update(question=question, passages=passages)
        return "Alternative grounded response."

    monkeypatch.setattr(service, "_retrieve", fake_retrieve)
    monkeypatch.setattr(service, "rewrite_query_for_retrieval", fake_rewrite)
    monkeypatch.setattr(service, "suggest_alternative", fake_alternative)

    result = service.answer_action(
        "alternative",
        "Because family pressure",
        history=[
            {"role": "user", "content": "I'm upset"},
            {"role": "assistant", "content": "What's weighing on you?"},
        ],
    )

    assert queries == [
        "I'm upset Because family pressure",
        "student wellbeing family pressure",
    ]
    assert rewritten_from == ["I'm upset Because family pressure"]
    assert alternative_input == {
        "question": "I'm upset Because family pressure",
        "passages": [passage],
    }
    assert result == "Alternative grounded response."


def test_safety_routed_answer_action_does_not_retrieve_or_call_model(
    monkeypatch,
) -> None:
    import src.backend_service as service

    monkeypatch.setattr(
        service,
        "_retrieve",
        lambda *args: (_ for _ in ()).throw(
            AssertionError("safety-routed action must not retrieve")
        ),
    )

    response = client.post(
        "/api/action",
        json={
            "action": "alternative",
            "question": "I want to die.",
        },
    )

    assert response.status_code == 422
    assert "safety-routed" in response.json()["detail"]["message"]


def test_backend_error_response_is_safe(monkeypatch) -> None:
    monkeypatch.setattr(
        api,
        "answer_question",
        lambda *args: (_ for _ in ()).throw(
            RetrievalError("private path and sensitive details")
        ),
    )

    response = client.post("/api/ask", json={"question": "A normal question"})

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "index_unavailable"
    assert "private path" not in response.text


def test_action_endpoint_runs_answer_control_in_backend(monkeypatch) -> None:
    received = {}

    def fake_action(action, question, answer, history):
        received.update(action=action, question=question, answer=answer, history=history)
        return f"{action}: {question}: {answer}"

    monkeypatch.setattr(api, "answer_action", fake_action)

    response = client.post(
        "/api/action",
        json={
            "action": "simplify",
            "question": "How can I support a peer?",
            "answer": "A grounded answer.",
            "history": [{"role": "user", "content": "My friend seems stressed."}],
        },
    )

    assert response.status_code == 200
    assert response.json()["answer"] == (
        "simplify: How can I support a peer?: A grounded answer."
    )
    assert received["history"] == [
        {"role": "user", "content": "My friend seems stressed."}
    ]


def test_model_error_maps_to_safe_backend_response(monkeypatch) -> None:
    monkeypatch.setattr(
        api,
        "answer_question",
        lambda *args: (_ for _ in ()).throw(
            AnswerGenerationError("Groq failed with key secret-value")
        ),
    )

    response = client.post("/api/ask", json={"question": "A normal question"})

    assert response.status_code == 503
    assert "secret-value" not in response.text
    assert "Groq service" in response.json()["detail"]["message"]
