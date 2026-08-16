import os

from openai import OpenAI


def _client() -> OpenAI:
    return OpenAI(
        base_url=os.environ.get("LLM_API_BASE", "https://api.openai.com/v1"),
        api_key=os.environ.get("LLM_API_KEY") or "not-needed",
    )


def generate(messages: list[dict]) -> str:
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    response = _client().chat.completions.create(model=model, messages=messages)
    return response.choices[0].message.content
