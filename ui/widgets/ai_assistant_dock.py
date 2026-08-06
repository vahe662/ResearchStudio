from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
)

from ui.instrumentation import Instrumentation
from ui.widgets.base_widgets import StandardDock
from ui.workers.worker_manager import WorkerManager


class AIAssistantDock(StandardDock):
    worker_completed = Signal()

    def __init__(self, assistant_service, parent=None):
        super().__init__("AI Assistant", parent, help_key="ai_assistant")
        self.assistant_service = assistant_service
        self.worker_manager = WorkerManager.instance()
        self.setObjectName("aiAssistantDock")
        self.setMinimumWidth(360)
        
        self.provider_label = QLabel(f"Provider: {assistant_service.provider.name}")
        self.main_layout.addWidget(self.provider_label)
        
        self.conversation = QTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlaceholderText("Ask about products, pricing, titles, reviews, keywords, suppliers, ingredients, recipes, or lye calculations.")
        self.main_layout.addWidget(self.conversation)
        
        row = QHBoxLayout()
        self.question = QLineEdit()
        self.question.setPlaceholderText("Ask Research Studio…")
        self.send_button = QPushButton("Ask")
        row.addWidget(self.question)
        row.addWidget(self.send_button)
        self.main_layout.addLayout(row)
        
        self.send_button.clicked.connect(self.ask)
        self.question.returnPressed.connect(self.ask)

    @Instrumentation.trace
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        # AI Assistant doesn't have automatic refresh work yet

    @Instrumentation.trace
    def ask(self):
        question = self.question.text().strip()
        if not question:
            return
            
        self.generation += 1
        self.conversation.append(f"<p><b>You:</b> {question}</p>")
        self.question.clear()
        self.send_button.setEnabled(False)
        self.set_loading(True)
        
        self.worker_manager.submit(
            self.assistant_service.ask, question,
            name="ai_ask",
            owner=self,
            generation=self.generation,
            callback=self._complete,
            error_callback=self._failed
        )

    @Instrumentation.trace
    def _complete(self, response):
        self.conversation.append(f"<p><b>Research Studio:</b><br>{response}</p>")
        self.worker_completed.emit()
        self._finished()

    @Instrumentation.trace
    def _failed(self, message):
        self.conversation.append(
            "<hr>"
            "<b><font color='red'>AI ERROR</font></b><br><br>"
            f"{message}<br><br>"
            f"<b>Provider:</b> {self.assistant_service.provider.name}<br>"
            f"<b>Model:</b> {self.assistant_service.provider.model}<br>"
        )
        self._finished()

    def _finished(self):
        self.send_button.setEnabled(True)
        self.set_loading(False)
