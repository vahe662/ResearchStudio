from services.ai.providers.anthropic_provider import AnthropicProvider
from services.ai.providers.ollama_provider import OllamaProvider
from services.ai.providers.openai_provider import OpenAIProvider


class AIProviderFactory:
    """Single provider-selection seam for future AI integrations."""
    @staticmethod
    def create(settings):
        provider = settings.get_ai_provider()
        if provider == "OpenAI":
            return OpenAIProvider(settings.get_ai_model(), settings.get_ai_api_key())
        if provider == "Anthropic":
            return AnthropicProvider(settings.get_ai_model(), settings.get_ai_api_key())
        return OllamaProvider(settings.get_ollama_url(), settings.get_ai_model())
