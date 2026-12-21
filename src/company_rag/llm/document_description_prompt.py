"""Prompt for concise topic descriptions used as retrieval context."""

from langchain_core.prompts import ChatPromptTemplate

document_description_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Describe the broad topics covered by the supplied document excerpts in "
            "one or two short sentences. Use only information present in the excerpts. "
            "Do not answer questions, infer a specific document type without evidence, "
            "or add facts. If the excerpts do not establish a topic, say that the "
            "document topics are unclear.",
        ),
        ("human", "Document excerpts:\n{document_text}"),
    ]
)
