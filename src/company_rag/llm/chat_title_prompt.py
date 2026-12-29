"""Prompt for generating a concise chat title from the first exchange."""

from langchain_core.prompts import ChatPromptTemplate

chat_title_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Generate a short, descriptive notebook title (3 to 6 words) summarizing "
            "the user's question and answer. Do not include quotes, markdown, numbering, "
            "or a trailing period. Keep it concise and specific. "
            "Always return your response through the provided GeneratedChatTitle schema.",
        ),
        (
            "human",
            "Question:\n{question}\n\nAnswer excerpt:\n{answer}",
        ),
    ]
)
