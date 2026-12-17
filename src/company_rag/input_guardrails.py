"""Basic question validation; scope and injection classification come later."""

from company_rag.models.query import QuestionInput as QuestionInput


def validate_question(question: object) -> str:
    """Return the cleaned question, or raise ValidationError before retrieval."""
    return QuestionInput(question=question).question
