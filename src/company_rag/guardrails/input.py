"""Validate the question before scope classification or tool selection."""

from company_rag.schemas.query import QuestionInput


def validate_question(question: object) -> str:
    """Return the cleaned question, or raise ValidationError before retrieval."""
    return QuestionInput(question=question).question
