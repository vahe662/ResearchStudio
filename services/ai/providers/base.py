from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Contract implemented by local and hosted AI model providers."""

    @property
    @abstractmethod
    def name(self):
        raise NotImplementedError

    @abstractmethod
    def generate(self, system_prompt, user_prompt):
        raise NotImplementedError

    def test_connection(self):
        """Return a user-facing status tuple without leaking transport errors."""
        return True, f"{self.name} is ready."
