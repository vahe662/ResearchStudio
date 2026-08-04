import requests

from services.ai.providers.base import AIProvider


class AnthropicProvider(AIProvider):
    def __init__(self, model, api_key): self.model, self.api_key = model, api_key
    @property
    def name(self): return f"Anthropic · {self.model}"
    def generate(self, system_prompt, user_prompt):
        if not self.api_key: raise RuntimeError("Add an Anthropic API key in Settings before using this provider.")
        try:
            response = requests.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}, json={"model": self.model, "max_tokens": 1000, "system": system_prompt, "messages": [{"role": "user", "content": user_prompt}]}, timeout=120)
            response.raise_for_status()
            return response.json()["content"][0]["text"].strip()
        except requests.RequestException as error:
            raise RuntimeError("Anthropic could not be reached. Check your API key and network connection.") from error
