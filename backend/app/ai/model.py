from langchain_openai import ChatOpenAI

from app.config import settings


class ModelUnavailable(RuntimeError):
    pass


def chat_model(*, streaming: bool = False) -> ChatOpenAI:
    key = settings.LLM_API_KEY
    if key is None or not key.get_secret_value():
        raise ModelUnavailable("请在后端环境配置 LLM_API_KEY")
    extra_body = {"thinking": {"type": "disabled"}} if settings.LLM_PROFILE == "deepseek" else None
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        base_url=settings.LLM_BASE_URL,
        api_key=key,
        timeout=settings.LLM_TIMEOUT,
        max_retries=0,
        streaming=streaming,
        stream_usage=False,
        use_responses_api=False,
        extra_body=extra_body,
    )
