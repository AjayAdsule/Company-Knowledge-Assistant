"""Validate the question before scope classification or tool selection."""

from company_rag.models.query import QuestionInput as QuestionInput


def validate_question(question: object) -> str:
    """Return the cleaned question, or raise ValidationError before retrieval."""
    return QuestionInput(question=question).question
