from PySide6.QtCore import QSettings


class SettingsService:
    ORGANIZATION = "Research Studio"
    APPLICATION = "Research Studio"

    def __init__(self):
        self.settings = QSettings(self.ORGANIZATION, self.APPLICATION)

    def get_search_pages(self):
        return int(self.settings.value("research/default_pages", 10))

    def set_search_pages(self, pages):
        self.settings.setValue("research/default_pages", pages)

    def get_open_research_on_startup(self):
        return self.settings.value("general/open_research_on_startup", False, type=bool)

    def set_open_research_on_startup(self, enabled):
        self.settings.setValue("general/open_research_on_startup", enabled)

    def get_ollama_url(self):
        return self.settings.value("ai/ollama_url", "http://localhost:11434")

    def get_ollama_model(self):
        return self.settings.value("ai/model", "llama3.2")

    def set_ollama_configuration(self, url, model):
        self.settings.setValue("ai/ollama_url", url.strip())
        self.settings.setValue("ai/model", model.strip())

    def get_ai_provider(self):
        return self.settings.value("ai/provider", "Ollama")

    def get_ai_model(self):
        return self.settings.value("ai/model", "llama3.2")

    def get_ai_api_key(self):
        return self.settings.value("ai/api_key", "")

    def set_ai_configuration(self, provider, model, api_key, ollama_url):
        self.settings.setValue("ai/provider", provider)
        self.settings.setValue("ai/model", model.strip())
        self.settings.setValue("ai/api_key", api_key.strip())
        self.settings.setValue("ai/ollama_url", ollama_url.strip())

    def get_geometry(self): return self.settings.value("window/geometry")
    def get_window_state(self): return self.settings.value("window/state")
    def save_window_state(self, geometry, state):
        self.settings.setValue("window/geometry", geometry)
        self.settings.setValue("window/state", state)

    def get_dark_mode(self): return self.settings.value("appearance/dark_mode", False, type=bool)
    def set_dark_mode(self, enabled): self.settings.setValue("appearance/dark_mode", enabled)

    def get_developer_mode(self): return self.settings.value("general/developer_mode", False, type=bool)
    def set_developer_mode(self, enabled): self.settings.setValue("general/developer_mode", enabled)

    def add_recent_search(self, query):
        query = query.strip()
        if not query: return
        items = self.settings.value("research/recent_searches", [], type=list)
        self.settings.setValue("research/recent_searches", [query, *[item for item in items if item.lower() != query.lower()]][:12])

    def get_recent_searches(self):
        return self.settings.value("research/recent_searches", [], type=list)
