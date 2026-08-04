from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import add_help_to_layout
from ui.workers.worker_manager import WorkerManager

class SettingsPage(BasePage):
    def __init__(self, settings_service, blacklist_repository, provider_factory, apply_theme, on_ai_changed):
        super().__init__()
        self.settings_service = settings_service
        self.blacklist_repository = blacklist_repository
        self.provider_factory = provider_factory
        self.apply_theme = apply_theme
        self.on_ai_changed = on_ai_changed
        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "settings", "Settings")

        form = QFormLayout()
        self.default_pages = QSpinBox()
        self.default_pages.setRange(1, 500)
        self.open_research = QCheckBox("Open the Research page when the application starts")
        self.ollama_url = QLineEdit()
        self.ollama_model = QLineEdit()
        self.provider_box = QComboBox(); self.provider_box.addItems(["Ollama", "OpenAI", "Anthropic"])
        self.api_key = QLineEdit(); self.api_key.setEchoMode(QLineEdit.Password)
        self.dark_mode = QCheckBox("Use dark mode")
        self.developer_mode = QCheckBox("Enable Developer Mode (Advanced Diagnostics)")
        self.test_button = QPushButton("Test Connection")
        self.refresh_models_button = QPushButton("Refresh Ollama Models")
        form.addRow("Default Etsy search pages:", self.default_pages)
        form.addRow("Startup:", self.open_research)
        form.addRow("Ollama URL:", self.ollama_url)
        form.addRow("AI provider:", self.provider_box)
        form.addRow("AI model:", self.ollama_model)
        form.addRow("Provider API key:", self.api_key)
        form.addRow("Appearance:", self.dark_mode)
        form.addRow("Advanced:", self.developer_mode)
        layout.addLayout(form)

        ai_actions = QHBoxLayout(); ai_actions.addWidget(self.test_button); ai_actions.addWidget(self.refresh_models_button); ai_actions.addStretch(); layout.addLayout(ai_actions)

        self.save_button = QPushButton("Save Settings")
        self.save_button.clicked.connect(self.save)
        self.test_button.clicked.connect(self.test_connection)
        self.refresh_models_button.clicked.connect(self.refresh_ollama_models)
        layout.addWidget(self.save_button)
        self.status = QLabel("")
        layout.addWidget(self.status)

        layout.addWidget(QLabel("Blacklist Rules"))
        self.blacklist_table = QTableWidget(0, 3)
        self.blacklist_table.setHorizontalHeaderLabels(["Type", "Rule", "Added"])
        self.blacklist_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.blacklist_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.blacklist_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.blacklist_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.blacklist_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
        self.blacklist_table.setColumnWidth(0, 100)
        self.blacklist_table.setColumnWidth(2, 150)
        layout.addWidget(self.blacklist_table)
        blacklist_actions = QHBoxLayout()
        self.undo_blacklist_button = QPushButton("Undo Selected Rule")
        self.undo_blacklist_button.clicked.connect(self.undo_blacklist)
        blacklist_actions.addWidget(self.undo_blacklist_button)
        blacklist_actions.addStretch()
        layout.addLayout(blacklist_actions)
        layout.addStretch()
        self.load()

    def load(self):
        self.default_pages.setValue(self.settings_service.get_search_pages())
        self.open_research.setChecked(self.settings_service.get_open_research_on_startup())
        self.ollama_url.setText(self.settings_service.get_ollama_url())
        self.ollama_model.setText(self.settings_service.get_ai_model())
        self.provider_box.setCurrentText(self.settings_service.get_ai_provider())
        self.api_key.setText(self.settings_service.get_ai_api_key())
        self.dark_mode.setChecked(self.settings_service.get_dark_mode())
        self.developer_mode.setChecked(self.settings_service.get_developer_mode())
        self.refresh_blacklist()

    def save(self):
        self.settings_service.set_search_pages(self.default_pages.value())
        self.settings_service.set_open_research_on_startup(self.open_research.isChecked())
        self.settings_service.set_ai_configuration(self.provider_box.currentText(), self.ollama_model.text(), self.api_key.text(), self.ollama_url.text())
        self.settings_service.set_dark_mode(self.dark_mode.isChecked())
        self.settings_service.set_developer_mode(self.developer_mode.isChecked())
        self.apply_theme(self.dark_mode.isChecked())
        self.on_ai_changed()
        self.status.setText("Settings saved and AI provider updated.")

    def refresh(self):
        super().refresh()
        self.refresh_blacklist()

    def test_connection(self):
        self.settings_service.set_ai_configuration(self.provider_box.currentText(), self.ollama_model.text(), self.api_key.text(), self.ollama_url.text())
        provider = self.provider_factory.create(self.settings_service)
        self.test_button.setEnabled(False)
        self.status.setText("Testing connection...")
        self.worker_manager.submit(
            provider.test_connection, 
            name="test_ai_connection", 
            owner=self,
            generation=self.generation,
            callback=self._on_test_finished
        )

    def _on_test_finished(self, result):
        ok, message = result
        self.status.setText(message)
        self.test_button.setEnabled(True)

    def refresh_ollama_models(self):
        if self.provider_box.currentText() != "Ollama":
            self.status.setText("Model discovery is available for Ollama. Hosted providers use the model entered above.")
            return
        
        provider = self.provider_factory.create(self.settings_service)
        self.refresh_models_button.setEnabled(False)
        self.status.setText("Fetching Ollama models...")
        self.worker_manager.submit(
            provider.list_models, 
            name="refresh_ollama", 
            owner=self,
            generation=self.generation,
            callback=self._on_models_fetched
        )

    def _on_models_fetched(self, models):
        self.refresh_models_button.setEnabled(True)
        if not models:
            self.status.setText("Ollama was not detected. Start Ollama and try again.")
            return
        self.ollama_model.setText(models[0])
        self.status.setText(f"Found {len(models)} Ollama model(s). Selected {models[0]}.")

    def refresh_blacklist(self):
        rules = self.blacklist_repository.get_all()
        try:
            self.blacklist_table.blockSignals(True)
            self.blacklist_table.setUpdatesEnabled(False)
            
            header = self.blacklist_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.blacklist_table.setRowCount(len(rules))
            for row_index, rule in enumerate(rules):
                type_item = QTableWidgetItem(rule["rule_type"].title())
                type_item.setData(Qt.UserRole, rule["id"])
                self.blacklist_table.setItem(row_index, 0, type_item)
                self.blacklist_table.setItem(row_index, 1, QTableWidgetItem(rule["value"]))
                self.blacklist_table.setItem(row_index, 2, QTableWidgetItem(rule["created_at"]))
                
            header.setSectionResizeMode(0, QHeaderView.Interactive)
            header.setSectionResizeMode(1, QHeaderView.Stretch)
            header.setSectionResizeMode(2, QHeaderView.Interactive)
        finally:
            self.blacklist_table.setUpdatesEnabled(True)
            self.blacklist_table.blockSignals(False)

    def undo_blacklist(self):
        item = self.blacklist_table.item(self.blacklist_table.currentRow(), 0)
        if item is None:
            return
        self.blacklist_repository.delete(item.data(Qt.UserRole))
        self.refresh_blacklist()
        self.status.setText("Blacklist rule removed.")
