import os

import httpx


class LLMError(Exception):
    pass


class LLMClient:
    """OpenAI-compatible chat client. Echoes the input when no key is set."""

    def reply(self, messages: list[dict[str, str]]) -> str:
        api_key = os.getenv("LLM_API_KEY")
        if not api_key:
            return f"Echo: {messages[-1]['content']}"
        base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        try:
            response = httpx.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": os.getenv("LLM_MODEL", "gpt-4o-mini"), "messages": messages},
                timeout=30,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise LLMError(str(exc)) from exc


def get_llm() -> LLMClient:
    return LLMClient()