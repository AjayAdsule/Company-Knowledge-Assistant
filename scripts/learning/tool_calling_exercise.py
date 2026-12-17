

from langchain_core.tools import tool

from company_rag.core.config import Settings
from company_rag.llm.provider import build_model


@tool
def get_demo_weather(city:str) ->dict:
    """
    Return fictional weather for learning excercise
    """
    return {
        "city":city,
        "temperature_c":25,
        "condition":"Fictional sunny weather"
    }
    
class ToolPreviewError(RuntimeError):
    """The model request or tool-selection validation failed."""
    
    
if __name__ == "__main__":
    stage = "model setup"
    try:
        model = build_model(Settings())
        stage ="tool binding"
        model_with_tools = model.bind_tools([get_demo_weather])
        print("Weather tool bound successfully.")
        response = model_with_tools.invoke(
            "What is demo weather in Mumbai? use the weather tool."
        )
        print(response.tool_calls)
    except Exception as exc:
        detail =type(exc).__name__
        status =getattr(exc, "status_code", None)
        if type(status) is int and 100 <= status <= 599:
            detail += f", HTTP {status}"
        raise ToolPreviewError(
            f"Tool preview failed during {stage} ({detail}). "
            "Check selected provider/model, endpoint, credentials, quota and tool-calling support."
        ) from None
        