from langchain_core.language_models.chat_models import BaseChatModel

from company_rag.core.config import Settings


def build_model(settings: Settings) -> BaseChatModel:
    """Construct the selected provider without making a model request."""
    if settings.ai_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.google_api_key,
            vertexai=False,
            timeout=30,
            max_retries=0,
        )

    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.qwen_model,
        api_key=settings.dashscope_api_key,
        base_url=settings.qwen_base_url,
        use_responses_api=False,
        timeout=30,
        max_retries=0,
    )
