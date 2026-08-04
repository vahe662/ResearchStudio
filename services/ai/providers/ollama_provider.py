"""Synchronous HTTP adapter for a locally running Ollama server.

The provider deliberately contains no Qt dependencies. Call it from a worker
thread when a request could block a PySide6 user interface.
"""

import logging
from typing import Any, List, Optional, Tuple, Union

import requests

from services.ai.providers.base import AIProvider


LOGGER = logging.getLogger(__name__)


class OllamaProvider(AIProvider):
    """Provide text generation and model discovery through Ollama's REST API."""

    DEFAULT_BASE_URL = "http://localhost:11434"
    DEFAULT_MODEL = "llama3.2"
    DEFAULT_TIMEOUT_SECONDS = 120
    MODEL_LIST_TIMEOUT_SECONDS = 5

    _GENERATE_ENDPOINT = "/api/generate"
    _MODEL_LIST_ENDPOINT = "/api/tags"

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        timeout: Union[int, float] = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        # Preserve the existing public attributes because settings and callers
        # may read or update them directly.
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def name(self) -> str:
        return f"Ollama · {self.model}"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a complete response from the configured Ollama model."""
        payload = {
            "model": self.model,
            "system": system_prompt,
            "prompt": user_prompt,
            "stream": False,
        }

        try:
            response = requests.post(
                self._url_for(self._GENERATE_ENDPOINT),
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()

            return self._extract_generated_text(response.json())
        except Exception as error:
            # Prompts and model output may contain user data, so diagnostics
            # intentionally log transport context only.
            LOGGER.debug(
                "Ollama generation failed for model %r at %s.",
                self.model,
                self.base_url,
                exc_info=True,
            )
            raise RuntimeError(self._format_generation_error(error)) from error

    def list_models(self) -> List[str]:
        """Return installed Ollama model names, or an empty list on failure."""
        try:
            response = requests.get(
                self._url_for(self._MODEL_LIST_ENDPOINT),
                timeout=self.MODEL_LIST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()

            models = self._extract_model_names(response.json())
            LOGGER.debug("Ollama model discovery found %d model(s).", len(models))
            return models
        except Exception:
            # This method is intentionally best-effort: the settings UI uses an
            # empty result to present its existing offline status message.
            LOGGER.debug(
                "Ollama model discovery failed at %s.",
                self.base_url,
                exc_info=True,
            )
            return []

    def test_connection(self) -> Tuple[bool, str]:
        """Verify Ollama is reachable and select the installed model variant."""
        models = self.list_models()

        if not models:
            return False, "Ollama server not detected."

        installed_model = self._find_installed_model(models)
        if installed_model is None:
            return False, self._format_missing_model_message(models)

        # Preserve the long-standing behavior of replacing a tag-less model
        # selection with the exact installed name reported by Ollama.
        self.model = installed_model

        return True, self._format_connected_message(models)

    def _url_for(self, endpoint: str) -> str:
        return f"{self.base_url}{endpoint}"

    def _find_installed_model(self, models: List[str]) -> Optional[str]:
        """Prefer an exact tag match, then retain the legacy family fallback."""
        if self.model in models:
            return self.model

        models_by_family = {
            self._model_family(model_name): model_name for model_name in models
        }
        return models_by_family.get(self._model_family(self.model))

    @staticmethod
    def _model_family(model_name: str) -> str:
        return model_name.split(":", maxsplit=1)[0]

    @staticmethod
    def _extract_generated_text(payload: Any) -> str:
        if not isinstance(payload, dict):
            raise RuntimeError("Ollama returned an invalid response.")

        # A missing response has historically been reported as an empty one;
        # retain that user-facing contract while validating malformed values.
        response_text = payload.get("response", "")
        if not isinstance(response_text, str):
            raise RuntimeError("Ollama returned an invalid response.")

        answer = response_text.strip()
        if not answer:
            raise RuntimeError("Ollama returned an empty response.")

        return answer

    @staticmethod
    def _extract_model_names(payload: Any) -> List[str]:
        if not isinstance(payload, dict):
            return []

        raw_models = payload.get("models")
        if not isinstance(raw_models, list):
            return []

        return [
            model_name
            for model in raw_models
            if isinstance(model, dict)
            and isinstance(model_name := model.get("name"), str)
            and model_name
        ]

    def _format_generation_error(self, error: Exception) -> str:
        return (
            "Ollama Exception\n\n"
            f"Type:\n{type(error).__name__}\n\n"
            f"Message:\n{error}\n\n"
            f"Model:\n{self.model}\n\n"
            f"URL:\n{self.base_url}"
        )

    def _format_missing_model_message(self, models: List[str]) -> str:
        installed_models = "\n".join(models)
        return (
            "Configured model:\n\n"
            f"{self.model}\n\n"
            "Installed models:\n\n"
            f"{installed_models}"
        )

    def _format_connected_message(self, models: List[str]) -> str:
        installed_models = "\n".join(models)
        return (
            "Connected successfully.\n\n"
            "Using:\n\n"
            f"{self.model}\n\n"
            "Installed models:\n\n"
            f"{installed_models}"
        )
