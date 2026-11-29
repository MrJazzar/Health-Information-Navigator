"""HTTP API for Mental Health Navigator's Python backend."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import STORAGE_DIR
from src.answer_generator import AnswerGenerationError, UnsupportedQuestionError
from src.backend_service import (
    answer_action,
    answer_question,
    public_error_message,
)
from src.embeddings import EmbeddingError
from src.pdf_processor import PDFProcessingError
from src.retriever import RetrievalError
from src.feedback import anonymous_session_id, delete_feedback, record_feedback
from pathlib import Path

logger = logging.getLogger(__name__)
app = FastAPI(
    title="Mental Health Navigator API",
    description="Local API for safety-first, source-grounded educational answers.",
    version="1.0.0",
)

WEB_DIR = Path(__file__).resolve().parent / "web"
FEEDBACK_PATH = STORAGE_DIR / "feedback.csv"
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1500)
    history: list[ConversationMessage] = Field(default_factory=list, max_length=10)
    memory_summary: str = Field(default="", max_length=1200)
    clarifications_asked: int = Field(default=0, ge=0, le=3)


class ActionRequest(QuestionRequest):
    action: Literal["simplify", "alternative"]
    answer: str | None = Field(default=None, max_length=12000)


class Passage(BaseModel):
    source_filename: str
    page_start: int | str
    pdf_page_start: int | str | None = None
    similarity: float
    text: str


class AnswerResponse(BaseModel):
    answer: str
    passages: list[Passage]
    safety_route: str | None
    response_kind: Literal["answer", "clarification"] = "answer"
    memory_summary: str = ""


class ActionResponse(BaseModel):
    answer: str


class HealthResponse(BaseModel):
    status: Literal["ok"]


class FeedbackRequest(BaseModel):
    category: Literal["helpful", "not_helpful", "report_issue"]
    session_id: str = Field(min_length=1, max_length=100)
    reason: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    status: Literal["saved"]


class DeleteFeedbackResponse(BaseModel):
    deleted: bool


@app.post("/api/feedback", response_model=FeedbackResponse)
def feedback(request: FeedbackRequest) -> FeedbackResponse:
    reason = (request.reason or "").strip()
    if request.category != "helpful" and not reason:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "feedback_reason_required",
                "message": "Please add a short reason before submitting this feedback.",
            },
        )
    record_feedback(
        FEEDBACK_PATH,
        request.category,
        request.session_id,
        technical_metadata="web-fetch",
        reason=reason,
    )
    return FeedbackResponse(status="saved")


@app.post("/api/feedback/delete", response_model=DeleteFeedbackResponse)
def delete_feedback_file() -> DeleteFeedbackResponse:
    return DeleteFeedbackResponse(deleted=delete_feedback(FEEDBACK_PATH))


def _raise_public_error(error: Exception) -> None:
    code, message = public_error_message(error)
    logger.warning("Backend request failed (%s): %s", code, type(error).__name__)
    status_code = 422 if code in {"unsupported_question", "invalid_action"} else 503
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message},
    ) from error


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/api/ask", response_model=AnswerResponse)
def ask(request: QuestionRequest) -> dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(
            status_code=422,
            detail={"code": "empty_question", "message": "Enter a question to get started."},
        )
    try:
        return answer_question(
            request.question,
            [message.model_dump() for message in request.history],
            request.memory_summary,
            request.clarifications_asked,
        )
    except (
        AnswerGenerationError,
        EmbeddingError,
        PDFProcessingError,
        RetrievalError,
        UnsupportedQuestionError,
        OSError,
    ) as error:
        _raise_public_error(error)


@app.post("/api/action", response_model=ActionResponse)
def action(request: ActionRequest) -> ActionResponse:
    if not request.question.strip():
        raise HTTPException(
            status_code=422,
            detail={"code": "empty_question", "message": "Enter a question to get started."},
        )
    try:
            answer = answer_action(
                request.action,
                request.question,
                request.answer,
                [message.model_dump() for message in request.history],
            )
    except (
        AnswerGenerationError,
        EmbeddingError,
        PDFProcessingError,
        RetrievalError,
        UnsupportedQuestionError,
        ValueError,
        OSError,
    ) as error:
        _raise_public_error(error)
    return ActionResponse(answer=answer)
