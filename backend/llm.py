from openai import OpenAI

from . import config


def create_client() -> OpenAI:
    return OpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        timeout=config.LLM_TIMEOUT,
        max_retries=0,
    )


def model_available() -> bool:
    with create_client() as client:
        return any(model.id == config.LLM_MODEL for model in client.models.list().data)
