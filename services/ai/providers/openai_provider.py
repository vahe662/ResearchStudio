import requests

from services.ai.providers.base import AIProvider


class OpenAIProvider(AIProvider):
    """Minimal HTTP adapter; credentials remain user-managed in application settings."""
    def __init__(self, model, api_key):
        self.model, self.api_key = model, api_key

    @property
    def name(self): return f"OpenAI · {self.model}"

    def generate(self, system_prompt, user_prompt):
        if not self.api_key: raise RuntimeError("Add an OpenAI API key in Settings before using this provider.")
        try:
            response = requests.post("https://api.openai.com/v1/chat/completions", headers={"Authorization": f"Bearer {self.api_key}"}, json={"model": self.model, "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]}, timeout=120)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
        except requests.RequestException as error:
            raise RuntimeError("OpenAI could not be reached. Check your API key and network connection.") from error
