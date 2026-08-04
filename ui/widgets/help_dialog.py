from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton
from PySide6.QtCore import Qt
import os

class HelpDialog(QDialog):
    """Reusable non-modal help dialog that displays markdown content."""
    _instances = {}

    @classmethod
    def show_help(cls, help_key, parent=None):
        if help_key in cls._instances:
            cls._instances[help_key].activateWindow()
            cls._instances[help_key].raise_()
            return cls._instances[help_key]
        
        dialog = cls(help_key, parent)
        cls._instances[help_key] = dialog
        dialog.show()
        return dialog

    def __init__(self, help_key, parent=None):
        super().__init__(parent)
        self.help_key = help_key
        self.setWindowTitle(f"Help: {help_key.replace('_', ' ').title()}")
        self.resize(600, 500)
        # Make it non-modal
        self.setModal(False)
        
        layout = QVBoxLayout(self)
        
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        layout.addWidget(self.browser)
        
        self.load_help(help_key)
        
    def load_help(self, help_key):
        # Determine file path - ui/help_content/<help_key>.md
        base_dir = os.path.dirname(os.path.dirname(__file__))
        help_path = os.path.join(base_dir, "help_content", f"{help_key}.md")
        
        if os.path.exists(help_path):
            try:
                with open(help_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    self.browser.setMarkdown(content)
            except Exception as e:
                self.browser.setText(f"Error reading help file: {e}")
        else:
            self.browser.setText(f"Help content for '{help_key}' not found.")

    def closeEvent(self, event):
        if self.help_key in HelpDialog._instances:
            del HelpDialog._instances[self.help_key]
        super().closeEvent(event)
